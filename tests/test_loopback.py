"""Exercise the actual HTTP and websocket transports, without a tunnel or Twilio account."""

import asyncio
import json
import socket
from xml.etree import ElementTree as ET

import httpx
import uvicorn
from twilio.request_validator import RequestValidator
from websockets.asyncio.client import connect

from levi.config import Settings
from levi.preflight import relay_check
from levi.server import create_app


def test_loopback(tmp_path):
    asyncio.run(exercise(tmp_path / "test.sqlite"))


async def exercise(db):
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

                async def post(path, sid):
                    form = {"From": "+12025550155", "CallSid": sid}
                    sig = signer.compute_signature(base + path, form)
                    res = await client.post(path, data=form, headers={"X-Twilio-Signature": sig})
                    res.raise_for_status()
                    return ET.fromstring(res.text)

                for sid in ["CA-first", "CA-redial", "CA-after-forget"]:
                    xml = await post("/voice", sid)
                    cr = xml.find("./Connect/ConversationRelay")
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
                                reply += data["token"]
                                if data["last"]:
                                    return reply

                        if sid == "CA-first":
                            assert "virtual" in await turn()
                            assert "save" in await turn("Call me Jo. My gig is tomorrow.")
                            for value in (True, False):
                                await ws.send(
                                    json.dumps(
                                        {"type": "info", "name": "agentSpeaking", "value": value}
                                    )
                                )
                            assert "next time" in await turn("Sure")
                        elif sid == "CA-redial":
                            assert "Jo, Levi here. How did your gig go?" in await turn()
                            assert "cleared" in await turn("Forget me")
                        else:
                            assert "virtual" in await turn()
                    await post("/voice/after", sid)
        finally:
            server.should_exit = True
            await task
