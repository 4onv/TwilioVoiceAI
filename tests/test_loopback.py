"""Exercise the actual HTTP and websocket transports, without a tunnel or Twilio account."""

import asyncio
import json
import socket
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

import httpx
import uvicorn
from twilio.request_validator import RequestValidator
from websockets.asyncio.client import connect

from levi.config import Settings
from levi.preflight import CheckFailed, relay_check, require
from levi.server import create_app


def test_loopback(tmp_path):
    asyncio.run(exercise(tmp_path / "test.sqlite"))


async def exercise(db, report=lambda _: None):
    base = "https://dev.example.org"
    auth = "local-only"
    signer = RequestValidator(auth)
    cfg = Settings(
        _env_file=None,
        public_base_url=base,
        kill_switch=False,
        twilio_auth_token=auth,
        memory_secret="s" * 32,
        database=str(db),
        llm_profile="fake",
        state_token="",
        gemini_api_key="",
        max_calls_per_number_per_day=6,
        call_soft_cap_seconds=240,
        call_hard_cap_seconds=300,
    )
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        host = "127.0.0.1:" + str(sock.getsockname()[1])
        server = uvicorn.Server(
            uvicorn.Config(create_app(cfg), log_level="error", ws="websockets-sansio")
        )
        task = asyncio.create_task(server.serve(sockets=[sock]))
        try:
            async with (
                asyncio.timeout(25),
                httpx.AsyncClient(base_url="http://" + host, trust_env=False) as client,
            ):
                while not server.started:
                    if task.done():
                        await task
                        raise RuntimeError("Server failed to start")
                    await asyncio.sleep(0.01)

                await relay_check(cfg, client, "ws://" + host + "/ws")
                report("Signed setup, interrupted greeting and identity reply")

                async def post(path, sid):
                    form = {"From": "+12025550155", "CallSid": sid}
                    sig = signer.compute_signature(base + path, form)
                    res = await client.post(path, data=form, headers={"X-Twilio-Signature": sig})
                    res.raise_for_status()
                    return ET.fromstring(res.text)

                for sid in ["CA-cut", "CA-first", "CA-redial", "CA-after-forget"]:
                    xml = await post("/voice", sid)
                    cr = xml.find("./Connect/ConversationRelay")
                    require(cr is not None, "Call admission failed")
                    sig = signer.compute_signature(cr.attrib["url"], {})
                    ticket = cr.find("Parameter").attrib["value"]
                    async with connect(
                        "ws://" + host + "/ws",
                        additional_headers={"X-Twilio-Signature": sig},
                        proxy=None,
                    ) as ws:
                        await ws.send(
                            json.dumps(
                                {
                                    "type": "setup",
                                    "callSid": sid,
                                    "customParameters": {"ticket": ticket},
                                }
                            )
                        )

                        async def turn(prompt=None):
                            if prompt:
                                await ws.send(
                                    json.dumps(
                                        {"type": "prompt", "voicePrompt": prompt, "last": True}
                                    )
                                )
                            reply = ""
                            while True:
                                data = json.loads(await ws.recv())
                                require(data.get("type") == "text", "Expected a spoken reply")
                                reply += data["token"]
                                if data["last"]:
                                    return reply

                        async def played():
                            for value in (True, False):
                                await ws.send(
                                    json.dumps(
                                        {"type": "info", "name": "agentSpeaking", "value": value}
                                    )
                                )

                        greeting = await turn()
                        if sid != "CA-redial":
                            require(
                                "virtual" in greeting and "Levi" in greeting, "Missing disclosure"
                            )
                            require("Jo," not in greeting and "gig" not in greeting, "Stale memory")
                        if sid in ("CA-cut", "CA-first"):
                            if sid == "CA-first":
                                report("Interrupted consent left the next call fresh")
                            prompt = await turn("Call me Jo. My gig is tomorrow.")
                            require("save" in prompt, "Missing consent question")
                            if sid == "CA-cut":
                                await ws.send(
                                    json.dumps(
                                        {"type": "interrupt", "utteranceUntilInterrupt": "Can I"}
                                    )
                                )
                                require(
                                    "next time" not in await turn("Yes"),
                                    "Clipped question accepted",
                                )
                            else:
                                await played()
                                require("next time" in await turn("Sure"), "Save failed")
                        elif sid == "CA-redial":
                            require(
                                "Jo, Levi here. How did your gig go?" in greeting, "Redial failed"
                            )
                            report("Full consent, save and personalized redial")
                            require("cleared" in await turn("Forget me"), "Deletion failed")
                        else:
                            report("Forget and fresh redial")
                            await ws.send(json.dumps({"type": "dtmf", "digit": "0"}))
                            require("signing off" in await turn(), "Missing keypad sign-off")
                            await played()
                            end = json.loads(await ws.recv())
                            require(end.get("type") == "end", "Missing end frame")
                            report("Keypad 0, sign-off and end frame")
                    after = await post("/voice/after", sid)
                    require(after.find("Hangup") is not None, "Missing hangup")
                report("Signed cleanup")
        finally:
            server.should_exit = True
            await task


if __name__ == "__main__":
    print("Local rehearsal only. No Twilio audio, public endpoint or live model.")
    try:
        with TemporaryDirectory() as directory:
            asyncio.run(
                exercise(Path(directory) / "local.sqlite", lambda step: print(f"PASS  {step}"))
            )
    except CheckFailed as exc:
        raise SystemExit(f"FAIL  {exc}") from None
    except TimeoutError:
        raise SystemExit("FAIL  Local rehearsal timed out") from None
