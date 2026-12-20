"""Check configuration locally, then optionally exercise a trusted team endpoint."""

import argparse
import asyncio
import json
import secrets
from xml.etree import ElementTree as ET

import httpx
from pydantic import ValidationError
from twilio.request_validator import RequestValidator
from websockets.asyncio.client import connect
from websockets.exceptions import WebSocketException

from .config import Settings
from .director import Reply, Session, load_kit
from .voice import Gemini, phrase


class CheckFailed(Exception):
    pass


def require(ok, message):
    if not ok:
        raise CheckFailed(message)


def configuration(cfg):
    missing = []
    for key in ("public_base_url", "twilio_auth_token", "memory_secret"):
        if not getattr(cfg, key):
            missing.append(key.upper())
    if cfg.memory_secret and len(cfg.memory_secret) < 32:
        missing.append("MEMORY_SECRET (too short)")
    if cfg.kill_switch:
        missing.append("KILL_SWITCH=false")
    require(not missing, "Voice disabled or incomplete. Check " + ", ".join(missing))


async def relay_check(cfg, client, ws_endpoint):
    """One signed synthetic call, with no phone, model, profile writes or live audio."""
    origin = cfg.public_base_url
    signer = RequestValidator(cfg.twilio_auth_token.get_secret_value())
    sid = "CA" + secrets.token_hex(16)
    fields = {"CallSid": sid, "From": "client:levi-preflight"}
    health = await client.get("/health")
    require(
        health.status_code == 200 and health.json().get("voice_enabled") is True,
        "Expected a voice-enabled server at /health. Check the tunnel and restart Levi.",
    )
    require(
        health.json().get("profile") == cfg.llm_profile,
        "Server profile differs from the local setting.",
    )

    async def post(path):
        sig = signer.compute_signature(origin + path, fields)
        res = await client.post(path, data=fields, headers={"X-Twilio-Signature": sig})
        require(
            res.status_code == 200,
            f"{path} returned {res.status_code}. Check the origin, token and reverse proxy.",
        )
        return ET.fromstring(res.text)

    try:
        root = await post("/voice")
        cr = root.find("./Connect/ConversationRelay")
        require(cr is not None, "No relay in TwiML. Check admission limits and kill switch.")
        require(
            root.find("Connect").get("action") == origin + "/voice/after",
            "Unexpected callback URL.",
        )
        expected = origin.replace("https://", "wss://") + "/ws"
        require(
            cr.get("url") == expected, "The returned relay address does not match PUBLIC_BASE_URL."
        )
        param = cr.find("./Parameter[@name='ticket']")
        require(param is not None and param.get("value"), "Missing relay ticket.")
        sig = signer.compute_signature(expected, {})
        async with connect(
            ws_endpoint,
            additional_headers={"X-Twilio-Signature": sig},
            proxy=None,
            open_timeout=6,
            close_timeout=2,
        ) as ws:
            await ws.send(
                json.dumps(
                    {
                        "type": "setup",
                        "callSid": sid,
                        "connectionType": "initial",
                        "customParameters": {"ticket": param.get("value")},
                    }
                )
            )

            async def reply():
                result = ""
                while True:
                    data = json.loads(await ws.recv())
                    require(data.get("type") == "text", "Expected a spoken reply.")
                    result += data["token"]
                    if data.get("last"):
                        return result.lower()

            require("levi" in await reply(), "The greeting did not identify Levi.")
            await ws.send(json.dumps({"type": "interrupt", "utteranceUntilInterrupt": ""}))
            await ws.send(
                json.dumps({"type": "prompt", "last": True, "voicePrompt": "Are you human?"})
            )
            require("virtual" in await reply(), "The interruption or identity check failed.")
    finally:
        ended = await post("/voice/after")
        require(ended.find("Hangup") is not None, "The callback did not return Hangup.")


async def model_check(cfg, client):
    require(
        cfg.llm_profile != "fake", "Set LLM_PROFILE=dev and configure the Gemini key and model."
    )
    s = Session("synthetic", persistent=False, scene="HANG")
    s.remember("user", "I'm nervous because tomorrow is my first time on stage.")
    model = Gemini(client, cfg.gemini_model, cfg.gemini_api_key.get_secret_value())
    out = await phrase(
        load_kit(), s, Reply("Ask about one detail of the performance.", True), model
    )
    require(
        out.source == "model",
        f"Gemini returned {out.source}. Check model access, response time and output restrictions.",
    )
    print(f"PASS  Gemini returned screened text. First model text in {out.first_ms} ms.")


async def run(args):
    cfg = Settings()
    load_kit()
    if args.model:
        async with httpx.AsyncClient(timeout=4) as client:
            await model_check(cfg, client)
        if not args.public:
            return
    configuration(cfg)
    print(f"PASS  Voice settings loaded. Profile {cfg.llm_profile}.")
    if not args.public:
        print(
            "Local configuration only. Run with --public to check the team's HTTPS and WSS endpoint."
        )
        return
    async with (
        asyncio.timeout(22),
        httpx.AsyncClient(
            base_url=cfg.public_base_url,
            timeout=6,
            follow_redirects=False,
            trust_env=False,
            headers={"ngrok-skip-browser-warning": "true"},
        ) as client,
    ):
        await relay_check(cfg, client, cfg.public_base_url.replace("https://", "wss://") + "/ws")
    print(
        "PASS  Signed webhook, socket, greeting, interruption and callback. No phone audio was tested."
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--public",
        action="store_true",
        help="Use a synthetic call slot on the configured team host",
    )
    p.add_argument(
        "--model", action="store_true", help="Send a synthetic prompt to Gemini (may use credits)"
    )
    try:
        asyncio.run(run(p.parse_args()))
    except CheckFailed as exc:
        p.exit(1, f"BLOCKED  {exc}\n")
    except ValidationError as exc:
        fields = ", ".join(
            ".".join(map(str, e["loc"])) or "voice/model credentials or limits"
            for e in exc.errors()
        )
        p.exit(1, f"BLOCKED  Review settings for {fields}. No secrets printed.\n")
    except (
        httpx.HTTPError,
        WebSocketException,
        TimeoutError,
        OSError,
        ValueError,
        ET.ParseError,
        KeyError,
        AttributeError,
        TypeError,
    ) as exc:
        p.exit(
            1,
            f"BLOCKED  {type(exc).__name__}. Check the server, HTTPS origin, WSS upgrade and provider settings.\n",
        )


if __name__ == "__main__":
    main()
