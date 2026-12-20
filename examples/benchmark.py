"""Time local relay turns and interrupted provider work. No external services."""

import asyncio
import json
import math
import socket
from time import perf_counter_ns
from xml.etree import ElementTree as ET

import httpx
import uvicorn
from twilio.request_validator import RequestValidator
from websockets.asyncio.client import connect

from examples.state_feed import observer, update
from levi.config import Settings
from levi.server import create_app

BASE = "https://example.org"
AUTH = "local-only"
TOKEN = "t" * 32
SID = "CA-synthetic"
WARMUP, SAMPLES = 5, 100


class Slow:
    def __init__(self):
        self.started = asyncio.Event()
        self.cancelled = asyncio.Event()

    async def stream(self, direction, history):
        self.started.set()
        try:
            await asyncio.sleep(1)
            yield "Stale answer."
        except asyncio.CancelledError:
            self.stopped_at = perf_counter_ns()
            self.cancelled.set()
            raise


async def send(ws, kind, **fields):
    await ws.send(json.dumps({"type": kind, **fields}))


async def reply(ws):
    text = ""
    first = None
    while True:
        raw = await ws.recv()
        if first is None:
            first = perf_counter_ns()
        frame = json.loads(raw)
        text += frame["token"]
        if frame["last"]:
            if "virtual" not in text or "Stale answer" in text:
                raise RuntimeError("Unexpected reply")
            return first


async def sample(ws, model):
    model.started.clear()
    model.cancelled.clear()
    await send(ws, "prompt", voicePrompt="I'm anxious", last=True)
    await model.started.wait()
    interrupt = perf_counter_ns()
    await send(ws, "interrupt", utteranceUntilInterrupt="")
    await model.cancelled.wait()
    prompt = perf_counter_ns()
    await send(ws, "prompt", voicePrompt="Are you human?", last=True)
    first = await reply(ws)
    return first - prompt, model.stopped_at - interrupt, first - interrupt


async def exercise(client, host, model):
    signer = RequestValidator(AUTH)

    async def post(path):
        data = {"From": "anonymous", "CallSid": SID}
        headers = {"X-Twilio-Signature": signer.compute_signature(BASE + path, data)}
        response = await client.post(path, data=data, headers=headers)
        response.raise_for_status()
        return ET.fromstring(response.text)

    xml = await post("/voice")
    cr = xml.find("./Connect/ConversationRelay")
    headers = {"X-Twilio-Signature": signer.compute_signature(cr.attrib["url"], {})}
    calls = {}
    feed = host + "/state"

    async def read(state):
        update(calls, json.loads(await state.recv()))

    async with connect(host + "/ws", additional_headers=headers, proxy=None) as ws:
        async with observer(feed, TOKEN) as state:
            await read(state)
            if calls:
                raise RuntimeError("Expected empty snapshot")
            await send(
                ws,
                "setup",
                callSid=SID,
                customParameters={"ticket": cr.find("Parameter").attrib["value"]},
            )
            await reply(ws)
            for expected in ("thinking", "sent"):
                await read(state)
                if [row["state"] for row in calls.values()] != [expected]:
                    raise RuntimeError("Unexpected state")
        async with observer(feed, TOKEN) as state:
            original = calls.copy()
            calls.clear()
            await read(state)
            if calls != original:
                raise RuntimeError("Reconnect lost the call")
        timings = [await sample(ws, model) for _ in range(WARMUP + SAMPLES)]
    async with observer(feed, TOKEN) as state:
        await read(state)
        await post("/voice/after")
        while calls:
            await read(state)
    return timings[WARMUP:]


async def main():
    cfg = Settings(
        _env_file=None,
        public_base_url=BASE,
        twilio_auth_token=AUTH,
        memory_secret="m" * 32,
        state_token=TOKEN,
        database=":memory:",
        kill_switch=False,
        llm_profile="fake",
        tts_voice="",
        gemini_api_key="",
        gemini_model="",
        call_soft_cap_seconds=240,
        call_hard_cap_seconds=300,
        max_calls_per_number_per_day=6,
        max_concurrent_calls=3,
    )
    model = Slow()
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        host = f"127.0.0.1:{sock.getsockname()[1]}"
        server = uvicorn.Server(
            uvicorn.Config(create_app(cfg, model), log_level="error", ws="websockets-sansio")
        )
        task = asyncio.create_task(server.serve(sockets=[sock]))
        try:
            async with (
                asyncio.timeout(30),
                httpx.AsyncClient(base_url="http://" + host, trust_env=False) as client,
            ):
                while not server.started:
                    if task.done():
                        await task
                        raise RuntimeError("Startup failed")
                    await asyncio.sleep(0.01)
                rows = await exercise(client, "ws://" + host, model)
        finally:
            server.should_exit = True
            await task
    print(f"Loopback only, {SAMPLES} samples after {WARMUP} warmups. Milliseconds.")
    for name, column in zip(
        ("prompt to text", "interrupt to cancel", "interrupt to text"), zip(*rows), strict=True
    ):
        values = sorted(column)
        median, tail = [values[math.ceil(len(values) * q) - 1] / 1e6 for q in (0.5, 0.95)]
        print(f"{name}: p50={median:.3f} p95={tail:.3f}")


if __name__ == "__main__":
    asyncio.run(main())
