"""Single-worker prototype. Only signed voice webhooks can create a call."""

import asyncio
import hmac
import json
import logging
import re
import secrets
import time
from collections import Counter
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass, field
from datetime import date
from urllib.parse import parse_qsl
from xml.etree import ElementTree as ET

import httpx
from fastapi import FastAPI, HTTPException, Request, Response, WebSocket, WebSocketDisconnect
from twilio.request_validator import RequestValidator

from .config import Settings
from .director import Director, Reply, Session, load_kit
from .memory import Memory, caller_key
from .voice import Gemini, phrase

log = logging.getLogger("uvicorn.error")

# Playback limits for the sign-off, in seconds. A lost notification must not strand a call.
SIGNOFF_START = 6
SIGNOFF_FINISH = 12
# Without speaker events, a quicker "yes" cannot be an answer to the save question.
CONSENT_DELAY = 2
# Trust "the caller is still talking" for this long without another speaker event.
CALLER_SPEECH_LIMIT = 60


@dataclass
class Call:
    session: Session
    ticket: str = field(default_factory=lambda: secrets.token_urlsafe(32))
    opened: bool = False
    active: bool = False
    expires: float = field(default_factory=lambda: time.monotonic() + 30)
    state: str = "admitted"


def xml(root):
    return Response(ET.tostring(root), media_type="application/xml")


def create_app(config=None, provider=None):
    cfg = config or Settings()
    base = cfg.public_base_url
    relay = base.replace("https://", "wss://") + "/ws"
    validator = RequestValidator(cfg.twilio_auth_token.get_secret_value())
    calls: dict[str, Call] = {}
    observers = set()
    seq = 0
    counts = Counter()
    today = date.today()

    @asynccontextmanager
    async def lifespan(app):
        memory = Memory(cfg.database)
        try:
            async with httpx.AsyncClient(timeout=3) as client:
                app.state.director = Director(memory, load_kit())
                app.state.model = provider
                if cfg.llm_profile != "fake":
                    app.state.model = Gemini(
                        client, cfg.gemini_model, cfg.gemini_api_key.get_secret_value()
                    )
                yield
        finally:
            memory.db.close()
            calls.clear()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    def event(call, reason=None, sequence=None):
        payload = {
            "type": "agent.state",
            "id": call.session.id,
            "scene": call.session.scene,
            "state": call.state,
        }
        if sequence is not None:
            payload["seq"] = sequence
        if reason is not None:
            payload["reason"] = reason
        return payload

    def publish(call, status, reason=None):
        nonlocal seq
        call.state = status
        seq += 1
        frame = event(call, reason, seq)
        for queue in observers:
            if queue.full():
                queue.get_nowait()
            queue.put_nowait(frame)

    def discard(sid, reason):
        if call := calls.pop(sid, None):
            call.session.scene = "END"
            publish(call, "ended", reason)

    def expire():
        for sid, c in list(calls.items()):
            if not c.active and time.monotonic() > c.expires:
                discard(sid, "expired")

    @app.get("/health")
    async def health():
        return {"status": "ok", "voice_enabled": not cfg.kill_switch, "profile": cfg.llm_profile}

    async def verified(req):
        try:
            fields = dict(parse_qsl((await req.body()).decode(), keep_blank_values=True))
        except UnicodeError as exc:
            raise HTTPException(400) from exc
        signature = req.headers.get("x-twilio-signature", "")
        if (
            not cfg.twilio_auth_token
            or req.url.query
            or not validator.validate(base + req.url.path, fields, signature)
        ):
            raise HTTPException(403)
        if not fields.get("CallSid"):
            raise HTTPException(400)
        return fields

    @app.post("/voice")
    async def answer(req: Request):
        nonlocal today
        data = await verified(req)
        root = ET.Element("Response")
        expire()
        if today != date.today():
            today = date.today()
            counts.clear()
        sid = data["CallSid"]
        source = data.get("From", "")
        known = bool(re.fullmatch(r"\+[1-9]\d{6,14}", source))
        key = caller_key(cfg.memory_secret.get_secret_value(), source if known else "private")
        call = calls.get(sid)
        if cfg.kill_switch or (
            not call
            and (
                len(calls) >= cfg.max_concurrent_calls
                or counts[key] >= cfg.max_calls_per_number_per_day
            )
        ):
            ET.SubElement(root, "Reject", reason="busy")
            return xml(root)
        if not call:
            counts[key] += 1
            call = calls[sid] = Call(Session(key, persistent=known))
            asyncio.get_running_loop().call_later(30.1, expire)
        attrs = {
            "url": relay,
            "interruptible": "any",
            "reportInputDuringAgentSpeech": "any",
            "events": "speaker-events",
            "dtmfDetection": "true",
            "applicationReconnect": "true",
        }
        if cfg.tts_voice:
            attrs.update(ttsProvider="ElevenLabs", voice=cfg.tts_voice)
        connect = ET.SubElement(root, "Connect", action=base + "/voice/after", method="POST")
        cr = ET.SubElement(connect, "ConversationRelay", attrs)
        ET.SubElement(cr, "Parameter", name="ticket", value=call.ticket)
        return xml(root)

    @app.post("/voice/after")
    async def after(req: Request):
        discard((await verified(req))["CallSid"], "hangup")
        return Response("<Response><Hangup/></Response>", media_type="application/xml")

    @app.websocket("/state")
    async def state(ws: WebSocket):
        # Trusted dashboard server only. Never embed this bearer token in a browser bundle.
        expected = "Bearer " + cfg.state_token.get_secret_value()
        if not cfg.state_token or not hmac.compare_digest(
            ws.headers.get("authorization", "").encode(), expected.encode()
        ):
            return await ws.close(code=1008)
        await ws.accept()
        queue = asyncio.Queue(32)
        snapshot = {
            "type": "snapshot",
            "seq": seq,
            "calls": [event(c) for c in calls.values() if c.opened],
        }
        observers.add(queue)

        async def stream():
            await ws.send_json(snapshot)
            while True:
                await ws.send_json(await queue.get())

        sender = asyncio.create_task(stream())
        try:
            while (await ws.receive())["type"] != "websocket.disconnect":
                await ws.close(code=1008)
                break
        finally:
            observers.discard(queue)
            sender.cancel()
            await asyncio.gather(sender, return_exceptions=True)

    @app.websocket("/ws")
    async def socket(ws: WebSocket):
        sig = ws.headers.get("x-twilio-signature", "")
        if (
            cfg.kill_switch
            or ws.url.query
            or not any(
                validator.validate(url + suffix, {}, sig)
                for url in (relay, base + "/ws")
                for suffix in ("", "/")
            )
        ):
            return await ws.close(code=1008)
        await ws.accept()
        try:
            setup = await asyncio.wait_for(ws.receive_json(), 5)
            expire()
            sid = setup.get("callSid")
            call = calls.get(sid)
            ticket = setup.get("customParameters", {}).get("ticket", "")
            if (
                setup.get("type") != "setup"
                or not call
                or call.active
                or not hmac.compare_digest(call.ticket, ticket)
                or (call.opened and setup.get("connectionType") != "reconnect")
            ):
                return await ws.close(code=1008)
        except WebSocketDisconnect:
            return
        except (TimeoutError, ValueError, AttributeError, TypeError, KeyError):
            return await ws.close(code=1008)
        call.active = True
        s = call.session
        director = app.state.director
        task = None
        speech_started = False
        playback_done = asyncio.Event()
        speaker_events = False
        caller_since = None
        sent_at = None
        error_replied = False

        async def speak(plan):
            nonlocal speech_started, sent_at
            started = time.monotonic()
            publish(call, "thinking")
            output = await phrase(director.kit, s, plan, app.state.model)
            if calls.get(sid) is not call:
                return
            speech_started = False
            playback_done.clear()
            # Keep whitespace between clauses for ConversationRelay.
            parts = re.split(r"(?<=[.!?])(?= )", output.text)
            for index, part in enumerate(parts):
                await ws.send_json(
                    {
                        "type": "text",
                        "token": part,
                        "last": index == len(parts) - 1,
                        "interruptible": not plan.end,
                    }
                )
            s.remember("model", output.text)
            s.last = sent_at = time.monotonic()
            publish(call, "sent")
            log.info(
                "Levi %s scene=%s source=%s first_model_ms=%s dispatch_ms=%d",
                s.id,
                s.scene,
                output.source,
                output.first_ms,
                round((s.last - started) * 1000),
            )
            if plan.end:
                with suppress(TimeoutError):
                    await asyncio.wait_for(playback_done.wait(), SIGNOFF_START)
                if speech_started and not playback_done.is_set():
                    with suppress(TimeoutError):
                        await asyncio.wait_for(playback_done.wait(), SIGNOFF_FINISH)
                if calls.get(sid) is not call:
                    return
                await ws.send_json(
                    {"type": "end", "handoffData": json.dumps({"reason": "signoff"})}
                )
                discard(sid, "signoff")

        def question_heard():
            """A "yes" only counts once the whole save question has been played."""
            if speaker_events:
                return playback_done.is_set()
            return sent_at is not None and time.monotonic() - sent_at >= CONSENT_DELAY

        async def cancel():
            if task:
                task.cancel()
                with suppress(asyncio.CancelledError, WebSocketDisconnect):
                    await task

        try:
            if call.opened:
                s.last = time.monotonic()
                s.drop_question()
                publish(call, "resumed")
                if s.scene == "END":
                    task = asyncio.create_task(speak(director.finish(s)))
                elif s.history and s.history[-1][0] == "user":
                    task = asyncio.create_task(speak(Reply(director.kit.recovery)))
            else:
                call.opened = True
                s.started = s.last = time.monotonic()
                task = asyncio.create_task(speak(director.start(s)))
            while calls.get(sid) is call:
                if task and task.done():
                    await task
                    task = None
                try:
                    msg = await asyncio.wait_for(ws.receive_json(), 1)
                except TimeoutError:
                    msg = {}
                kind = msg.get("type")
                now = time.monotonic()
                if kind == "info" and msg.get("name") in ("agentSpeaking", "clientSpeaking"):
                    value = str(msg.get("value", "")).lower()
                    if value in ("true", "false"):
                        s.last = now
                        if msg["name"] == "clientSpeaking":
                            caller_since = now if value == "true" else None
                        else:
                            speaker_events = True
                            if value == "true":
                                speech_started = True
                                publish(call, "speaking")
                            elif speech_started:
                                speech_started = False
                                playback_done.set()
                                publish(call, "listening")
                if s.scene == "END":
                    continue
                if caller_since is not None:
                    if now - caller_since < CALLER_SPEECH_LIMIT:
                        s.last = now
                    else:
                        caller_since = None
                if now - s.started >= cfg.call_hard_cap_seconds:
                    await cancel()
                    task = asyncio.create_task(speak(director.finish(s)))
                elif kind == "interrupt":
                    await cancel()
                    task = None
                    speech_started = False
                    s.interrupt(str(msg.get("utteranceUntilInterrupt", "")))
                    publish(call, "listening")
                elif kind == "prompt" and msg.get("last") is True:
                    await cancel()
                    error_replied = False
                    text = msg.get("voicePrompt", "")
                    if not isinstance(text, str):
                        raise ValueError("prompt")
                    if s.pending and not question_heard():
                        s.pending = False
                    playback_done.clear()
                    sent_at = None
                    plan = director.on_caller_turn(s, text)
                    if plan.improvise:
                        s.remember("user", text[:600])
                    task = asyncio.create_task(speak(plan))
                elif kind == "dtmf" and msg.get("digit") == "0":
                    await cancel()
                    task = asyncio.create_task(speak(director.finish(s)))
                elif kind == "error":
                    await cancel()
                    s.drop_question()
                    if error_replied:
                        # Avoid an endless loop if the provider rejects recovery text too.
                        await ws.send_json(
                            {"type": "end", "handoffData": json.dumps({"reason": "relay_error"})}
                        )
                        discard(sid, "relay_error")
                        break
                    error_replied = True
                    task = asyncio.create_task(speak(Reply(director.kit.recovery)))
                elif (
                    not task
                    and caller_since is None
                    and (
                        plan := director.on_tick(
                            s, now, cfg.call_soft_cap_seconds, cfg.call_hard_cap_seconds
                        )
                    )
                ):
                    task = asyncio.create_task(speak(plan))
        except WebSocketDisconnect:
            pass
        except (ValueError, AttributeError, KeyError):
            await ws.close(code=1008)
        finally:
            call.active = False
            call.expires = time.monotonic() + 12
            if sid in calls:
                publish(call, "disconnected")
                asyncio.get_running_loop().call_later(12.1, expire)
            await cancel()

    return app
