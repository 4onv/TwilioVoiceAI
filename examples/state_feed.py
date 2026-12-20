"""Run with python -m examples.state_feed on a trusted server."""

import asyncio
import json

from websockets.asyncio.client import connect

from levi.config import Settings


def update(calls, message):
    if message["type"] == "snapshot":
        calls.clear()
        calls.update({call["id"]: call for call in message["calls"]})
    elif message["type"] == "agent.state":
        if message["state"] == "ended":
            calls.pop(message["id"], None)
        else:
            calls[message["id"]] = message


def observer(url, token):
    return connect(url, additional_headers={"Authorization": f"Bearer {token}"}, proxy=None)


async def main():
    cfg = Settings()
    if not cfg.public_base_url or not cfg.state_token:
        raise SystemExit("Set PUBLIC_BASE_URL and STATE_TOKEN on the trusted host.")
    url = cfg.public_base_url.replace("https://", "wss://") + "/state"
    calls = {}
    async with observer(url, cfg.state_token.get_secret_value()) as ws:
        async for frame in ws:
            update(calls, json.loads(frame))
            print([(row["scene"], row["state"]) for row in calls.values()], flush=True)


if __name__ == "__main__":
    asyncio.run(main())
