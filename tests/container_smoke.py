"""Call a running Levi container with a synthetic caller. Pytest does not collect this file.

Run `save`, replace the container, then run `recall`. Settings come from the same .env.
"""

import argparse
import asyncio
import json
import secrets
from xml.etree import ElementTree as ET

import httpx
from twilio.request_validator import RequestValidator
from websockets.asyncio.client import connect

from levi.config import Settings
from levi.preflight import relay_check, require

HOST = "127.0.0.1:8080"
CALLER = "+12025550155"


async def call(cfg, client, script):
    """Place one signed call. `script` is a list of (caller line, expected reply fragment)."""
    signer = RequestValidator(cfg.twilio_auth_token.get_secret_value())
    form = {"From": CALLER, "CallSid": "CA" + secrets.token_hex(16)}

    async def post(path):
        sig = signer.compute_signature(cfg.public_base_url + path, form)
        res = await client.post(path, data=form, headers={"X-Twilio-Signature": sig})
        res.raise_for_status()
        return ET.fromstring(res.text)

    relay = (await post("/voice")).find("./Connect/ConversationRelay")
    require(relay is not None, "The call was refused.")
    sig = signer.compute_signature(relay.attrib["url"], {})
    try:
        async with connect(
            f"ws://{HOST}/ws", additional_headers={"X-Twilio-Signature": sig}, proxy=None
        ) as ws:

            async def send(**frame):
                await ws.send(json.dumps(frame))

            ticket = relay.find("Parameter").attrib["value"]
            await send(type="setup", callSid=form["CallSid"], customParameters={"ticket": ticket})
            for line, expected in script:
                if line:
                    await send(type="prompt", voicePrompt=line, last=True)
                reply = ""
                while True:
                    frame = json.loads(await ws.recv())
                    reply += frame["token"]
                    if frame["last"]:
                        break
                require(expected in reply, f"Expected {expected!r} in {reply!r}")
                for value in (True, False):
                    await send(type="info", name="agentSpeaking", value=value)
    finally:
        await post("/voice/after")


async def main(stage):
    cfg = Settings()
    async with (
        asyncio.timeout(30),
        httpx.AsyncClient(base_url=f"http://{HOST}", trust_env=False) as client,
    ):
        unsigned = await client.post("/voice", data={"From": CALLER, "CallSid": "CA0"})
        require(unsigned.status_code == 403, "An unsigned request was not refused.")
        if stage == "save":
            await relay_check(cfg, client, f"ws://{HOST}/ws")
            await call(
                cfg,
                client,
                [
                    (None, "virtual"),
                    ("Call me Jo. My gig is tomorrow.", "save"),
                    ("Sure", "next time"),
                ],
            )
        else:
            await call(
                cfg,
                client,
                [(None, "Jo, Levi here. How did your gig go?"), ("Forget me", "cleared")],
            )
            await call(cfg, client, [(None, "virtual")])
    print(f"PASS  {stage}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["save", "recall"])
    asyncio.run(main(parser.parse_args().stage))
