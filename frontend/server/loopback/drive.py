"""End-to-end signed loopback driver verifying FastAPI /state -> Live BFF -> SSE.

Reuses the backend's FastAPI app, Settings and twilio.request_validator directly.
Runs entirely on 127.0.0.1 with an isolated temporary SQLite database and synthetic secrets.
"""

from __future__ import annotations

import asyncio
import json
import os
import secrets
import socket
import sys
import tempfile
from pathlib import Path
from xml.etree import ElementTree as ET

import httpx
import uvicorn
from twilio.request_validator import RequestValidator
from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed, InvalidStatus

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from levi.config import Settings
from levi.server import create_app

PUBLIC_BASE = "https://dev.example.org"
CALLER_A = "+12025550155"
CALLER_B = "+12025550199"


def find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


async def wait_for(predicate, timeout: float = 8.0, label: str = "condition") -> None:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while loop.time() < deadline:
        if predicate():
            return
        await asyncio.sleep(0.03)
    raise AssertionError(f"Timed out waiting for {label}")


async def consume_sse(
    bff_base: str,
    events: list[dict],
    raw_frames: list[str],
    stop_event: asyncio.Event,
) -> None:
    async with (
        httpx.AsyncClient(base_url=bff_base, trust_env=False, timeout=None) as client,
        client.stream("GET", "/events") as resp,
    ):
        assert resp.status_code == 200, f"Expected SSE 200, got {resp.status_code}"
        buf = ""
        async for chunk in resp.aiter_text():
            if stop_event.is_set():
                break
            buf += chunk
            while "\n\n" in buf:
                frame, buf = buf.split("\n\n", 1)
                raw_frames.append(frame)
                data_lines = [
                    line[5:].strip() for line in frame.splitlines() if line.startswith("data:")
                ]
                if data_lines:
                    events.append(json.loads("".join(data_lines)))


async def verify_negative_state_auth(fastapi_host: str, valid_token: str) -> None:
    # 1. Invalid bearer must be rejected at handshake (HTTP 403 on FastAPI/Starlette)
    rejected = False
    try:
        async with connect(
            f"ws://{fastapi_host}/state",
            additional_headers={"Authorization": f"Bearer {'x' * 32}"},
            proxy=None,
        ):
            pass
    except InvalidStatus as exc:
        assert exc.response.status_code == 403, (
            f"Expected HTTP 403 on invalid bearer, got {exc.response.status_code}"
        )
        rejected = True
    except ConnectionClosed as exc:
        assert exc.code == 1008
        rejected = True
    assert rejected, "Invalid bearer token was unexpectedly accepted"

    # 2. Separate negative-test client sending an application frame after accept must get 1008
    async with connect(
        f"ws://{fastapi_host}/state",
        additional_headers={"Authorization": f"Bearer {valid_token}"},
        proxy=None,
    ) as ws:
        snap = json.loads(await ws.recv())
        assert snap["type"] == "snapshot"
        await ws.send("unexpected-client-frame")
        closed_code = None
        try:
            await ws.recv()
        except ConnectionClosed as exc:
            closed_code = exc.code
        assert closed_code == 1008, f"Expected close code 1008 on client write, got {closed_code}"


async def run_loopback() -> None:
    auth_token = "synthetic-twilio-" + secrets.token_hex(8)
    memory_secret = "mem-" + secrets.token_hex(20)
    state_token = "SENTINEL_STATE_" + secrets.token_hex(20)
    signer = RequestValidator(auth_token)

    server_entry = REPO_ROOT / "frontend" / "server" / "dist" / "index.js"
    if not server_entry.exists():
        raise RuntimeError(
            "frontend/server/dist/index.js not found. Run `npm run build` inside frontend/ first."
        )

    with tempfile.TemporaryDirectory(prefix="levi-loopback-") as tmp_dir:
        db_path = Path(tmp_dir) / "loopback.sqlite"
        cfg = Settings(
            _env_file=None,
            public_base_url=PUBLIC_BASE,
            kill_switch=False,
            twilio_auth_token=auth_token,
            memory_secret=memory_secret,
            state_token=state_token,
            database=str(db_path),
            llm_profile="fake",
        )

        # 1. Start isolated temporary FastAPI worker on 127.0.0.1
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.bind(("127.0.0.1", 0))
        fastapi_port = int(sock.getsockname()[1])
        fastapi_host = f"127.0.0.1:{fastapi_port}"
        uvicorn_server = uvicorn.Server(
            uvicorn.Config(create_app(cfg), log_level="error", ws="websockets-sansio")
        )
        fastapi_task = asyncio.create_task(uvicorn_server.serve(sockets=[sock]))

        bff_port = find_free_port()
        bff_base = f"http://127.0.0.1:{bff_port}"
        bff_proc: asyncio.subprocess.Process | None = None
        sse_stop = asyncio.Event()
        sse_task: asyncio.Task[None] | None = None
        sse_events: list[dict] = []
        raw_sse_frames: list[str] = []
        collected_tickets: list[str] = []

        try:
            while not uvicorn_server.started:
                if fastapi_task.done():
                    await fastapi_task
                    raise RuntimeError("FastAPI failed to start")
                await asyncio.sleep(0.02)

            # Negative auth + read-only enforcement checks directly on FastAPI /state
            await verify_negative_state_auth(fastapi_host, state_token)
            print(
                "[loopback] OK: FastAPI /state rejected invalid bearer (403) and client write (1008)"
            )

            # 2. Start real Node BFF in Live mode
            bff_env = {
                **os.environ,
                "BOOTH_MODE": "live",
                "PORT": str(bff_port),
                "STATE_WS_URL": f"ws://{fastapi_host}/state",
                "STATE_TOKEN": state_token,
            }
            bff_proc = await asyncio.create_subprocess_exec(
                "node",
                str(server_entry),
                cwd=str(REPO_ROOT / "frontend"),
                env=bff_env,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

            async with httpx.AsyncClient(
                base_url=bff_base, trust_env=False, timeout=5.0
            ) as bff_http:
                await wait_for(
                    lambda: bff_proc.returncode is None, timeout=2.0, label="BFF process alive"
                )
                # Wait for BFF /api/health to report ready=True (upstream snapshot received)
                for _ in range(100):
                    try:
                        r = await bff_http.get("/api/health")
                        if r.status_code == 200 and r.json().get("ready") is True:
                            assert r.json() == {"status": "ok", "mode": "live", "ready": True}
                            break
                    except httpx.HTTPError:
                        pass
                    await asyncio.sleep(0.05)
                else:
                    raise AssertionError("BFF never became ready in live mode")

                # Verify foreign Host, foreign Origin on GET /events, and Demo routes are blocked
                bad_host = await bff_http.get("/api/health", headers={"Host": "evil.example.com"})
                assert bad_host.status_code == 403
                bad_origin_sse = await bff_http.get(
                    "/events", headers={"Origin": "https://evil.example.com"}
                )
                assert bad_origin_sse.status_code == 403
                assert "INVALID_ORIGIN" in bad_origin_sse.text
                demo_blocked = await bff_http.post(
                    "/api/demo/reset",
                    headers={"Origin": "http://127.0.0.1:5173"},
                )
                assert demo_blocked.status_code == 403

                # Open browser-side SSE stream from BFF
                sse_task = asyncio.create_task(
                    consume_sse(bff_base, sse_events, raw_sse_frames, sse_stop)
                )
                await wait_for(
                    lambda: any(
                        e.get("type") == "snapshot" and e.get("sourceStatus") == "connected"
                        for e in sse_events
                    ),
                    label="initial live SSE snapshot",
                )
                print(
                    "[loopback] OK: Live BFF connected to FastAPI /state and streamed initial snapshot"
                )

                async with httpx.AsyncClient(
                    base_url=f"http://{fastapi_host}", trust_env=False, timeout=10.0
                ) as gw:

                    async def signed_post(path: str, sid: str, caller: str) -> ET.Element:
                        form = {"From": caller, "CallSid": sid}
                        sig = signer.compute_signature(PUBLIC_BASE + path, form)
                        res = await gw.post(path, data=form, headers={"X-Twilio-Signature": sig})
                        res.raise_for_status()
                        return ET.fromstring(res.text)

                    async def turn(ws, prompt: str | None = None) -> str:
                        if prompt is not None:
                            await ws.send(
                                json.dumps({"type": "prompt", "voicePrompt": prompt, "last": True})
                            )
                        reply = ""
                        while True:
                            msg = json.loads(await ws.recv())
                            if msg["type"] == "text":
                                reply += msg["token"]
                                if msg["last"]:
                                    return reply

                    # 3. Call 1 (Caller A: Sam) -> CHECK_IN, consent save, interrupt, reconnect, bye
                    xml1 = await signed_post("/voice", "CA-loopback-1", CALLER_A)
                    cr1 = xml1.find("./Connect/ConversationRelay")
                    assert cr1 is not None
                    ticket1 = cr1.find("Parameter").attrib["value"]
                    collected_tickets.append(ticket1)
                    ws_sig = signer.compute_signature(cr1.attrib["url"], {})

                    async with connect(
                        f"ws://{fastapi_host}/ws",
                        additional_headers={"X-Twilio-Signature": ws_sig},
                        proxy=None,
                    ) as ws1:
                        await ws1.send(
                            json.dumps(
                                {
                                    "type": "setup",
                                    "callSid": "CA-loopback-1",
                                    "customParameters": {"ticket": ticket1},
                                }
                            )
                        )
                        assert "virtual" in await turn(ws1)
                        # Exercise speaker-events -> speaking -> listening over real FastAPI /state
                        await ws1.send(
                            json.dumps({"type": "info", "name": "agentSpeaking", "value": "true"})
                        )
                        await wait_for(
                            lambda: any(
                                e.get("type") == "agent.state" and e.get("state") == "speaking"
                                for e in sse_events
                            ),
                            label="speaking event from agentSpeaking=true",
                        )
                        await ws1.send(
                            json.dumps({"type": "info", "name": "agentSpeaking", "value": "false"})
                        )
                        assert "save" in await turn(ws1, "Call me Sam. My audition is tomorrow.")
                        # Consent counts only after the whole question has been played.
                        for value in ("true", "false"):
                            await ws1.send(
                                json.dumps(
                                    {"type": "info", "name": "agentSpeaking", "value": value}
                                )
                            )
                        assert "next time" in await turn(ws1, "Yes, please.")

                        # Trigger barge-in interrupt -> expect "listening" on BFF SSE
                        await ws1.send(
                            json.dumps({"type": "interrupt", "utteranceUntilInterrupt": ""})
                        )
                        await wait_for(
                            lambda: any(
                                e.get("type") == "agent.state" and e.get("state") == "listening"
                                for e in sse_events
                            ),
                            label="listening event after interrupt",
                        )

                    # Drop relay socket -> expect "disconnected" on BFF SSE
                    await wait_for(
                        lambda: any(
                            e.get("type") == "agent.state" and e.get("state") == "disconnected"
                            for e in sse_events
                        ),
                        label="disconnected event on relay drop",
                    )

                    # Reconnect with same ticket & connectionType=reconnect -> expect "resumed"
                    async with connect(
                        f"ws://{fastapi_host}/ws",
                        additional_headers={"X-Twilio-Signature": ws_sig},
                        proxy=None,
                    ) as ws1_re:
                        await ws1_re.send(
                            json.dumps(
                                {
                                    "type": "setup",
                                    "callSid": "CA-loopback-1",
                                    "connectionType": "reconnect",
                                    "customParameters": {"ticket": ticket1},
                                }
                            )
                        )
                        await wait_for(
                            lambda: any(
                                e.get("type") == "agent.state" and e.get("state") == "resumed"
                                for e in sse_events
                            ),
                            label="resumed event on relay reconnect",
                        )
                        assert "signing off" in await turn(ws1_re, "bye")
                        end_msg = json.loads(await ws1_re.recv())
                        assert end_msg["type"] == "end"
                    await signed_post("/voice/after", "CA-loopback-1", CALLER_A)
                    await wait_for(
                        lambda: any(
                            e.get("type") == "agent.state"
                            and e.get("state") == "ended"
                            and e.get("reason") == "signoff"
                            for e in sse_events
                        ),
                        label="ended event with signoff reason after Call 1",
                    )
                    call1_ids = {
                        e["id"]
                        for e in sse_events
                        if e.get("type") == "agent.state" and e.get("scene") == "CHECK_IN"
                    }
                    assert len(call1_ids) == 1
                    print(
                        "[loopback] OK: Call 1 verified CHECK_IN -> interrupt -> reconnect -> ended"
                    )

                    # 4. Call 2 (Caller B: distinct synthetic number) -> strict caller separation
                    xml2 = await signed_post("/voice", "CA-loopback-2", CALLER_B)
                    cr2 = xml2.find("./Connect/ConversationRelay")
                    assert cr2 is not None
                    ticket2 = cr2.find("Parameter").attrib["value"]
                    collected_tickets.append(ticket2)
                    async with connect(
                        f"ws://{fastapi_host}/ws",
                        additional_headers={"X-Twilio-Signature": ws_sig},
                        proxy=None,
                    ) as ws2:
                        await ws2.send(
                            json.dumps(
                                {
                                    "type": "setup",
                                    "callSid": "CA-loopback-2",
                                    "customParameters": {"ticket": ticket2},
                                }
                            )
                        )
                        greeting_b = await turn(ws2)
                        assert "virtual" in greeting_b
                        assert "Sam" not in greeting_b and "audition" not in greeting_b
                    await signed_post("/voice/after", "CA-loopback-2", CALLER_B)
                    print("[loopback] OK: Call 2 verified strict caller isolation")

                    # 5. Call 3 (Caller A redials) -> FOLLOW_UP on BFF SSE with distinct call ID
                    xml3 = await signed_post("/voice", "CA-loopback-3", CALLER_A)
                    cr3 = xml3.find("./Connect/ConversationRelay")
                    assert cr3 is not None
                    ticket3 = cr3.find("Parameter").attrib["value"]
                    collected_tickets.append(ticket3)
                    async with connect(
                        f"ws://{fastapi_host}/ws",
                        additional_headers={"X-Twilio-Signature": ws_sig},
                        proxy=None,
                    ) as ws3:
                        await ws3.send(
                            json.dumps(
                                {
                                    "type": "setup",
                                    "callSid": "CA-loopback-3",
                                    "customParameters": {"ticket": ticket3},
                                }
                            )
                        )
                        greeting_a2 = await turn(ws3)
                        assert "Sam, Levi here. How did your audition go?" in greeting_a2
                        assert "chorus" in await turn(ws3, "I got the part!")
                        assert "cleared" in await turn(ws3, "Forget me.")

                        await wait_for(
                            lambda: any(
                                e.get("type") == "agent.state" and e.get("scene") == "FOLLOW_UP"
                                for e in sse_events
                            ),
                            label="FOLLOW_UP event on redial",
                        )
                    await signed_post("/voice/after", "CA-loopback-3", CALLER_A)
                    follow_up_ids = {
                        e["id"]
                        for e in sse_events
                        if e.get("type") == "agent.state" and e.get("scene") == "FOLLOW_UP"
                    }
                    assert follow_up_ids and follow_up_ids.isdisjoint(call1_ids)
                    print(
                        "[loopback] OK: Call 3 redial entered FOLLOW_UP with distinct anonymous ID"
                    )

                # 6. Manual Live Resync endpoint check
                snap_count_before = sum(1 for e in sse_events if e.get("type") == "snapshot")
                resync_res = await bff_http.post(
                    "/api/resync",
                    headers={"Origin": "http://127.0.0.1:5173"},
                )
                assert resync_res.status_code == 200
                await wait_for(
                    lambda: (
                        sum(1 for e in sse_events if e.get("type") == "snapshot")
                        > snap_count_before
                    ),
                    label="fresh snapshot after manual resync",
                )
                print("[loopback] OK: Manual /api/resync delivered fresh snapshot")

                # 7. Privacy & Secret Exposure Audit across all SSE frames
                all_sse_text = "\n".join(raw_sse_frames)
                forbidden = [
                    state_token,
                    auth_token,
                    memory_secret,
                    CALLER_A,
                    CALLER_B,
                    "Sam",
                    "audition",
                    "CA-loopback-1",
                    "CA-loopback-2",
                    "CA-loopback-3",
                    *collected_tickets,
                ]
                for secret in forbidden:
                    assert secret not in all_sse_text, (
                        "Sensitive value leaked into SSE stream (redacted)"
                    )
                print("[loopback] OK: Zero secrets or caller PII exposed in SSE stream")

        finally:
            sse_stop.set()
            if sse_task:
                sse_task.cancel()
                try:
                    await sse_task
                except (asyncio.CancelledError, httpx.HTTPError):
                    pass
            if bff_proc and bff_proc.returncode is None:
                bff_proc.terminate()
                try:
                    await asyncio.wait_for(bff_proc.wait(), timeout=3.0)
                except TimeoutError:
                    bff_proc.kill()
            uvicorn_server.should_exit = True
            await fastapi_task
            sock.close()

    print("[loopback] ALL CHECKS PASSED")


if __name__ == "__main__":
    asyncio.run(run_loopback())
