import asyncio
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from xml.etree import ElementTree as ET

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocket, WebSocketDisconnect
from twilio.request_validator import RequestValidator

from levi.config import Settings
from levi.server import create_app

BASE = "https://example.org"
SECRET = "test-only"
TOKEN = "a" * 32


def signature(url, params=None):
    return {"X-Twilio-Signature": RequestValidator(SECRET).compute_signature(url, params or {})}


def post(client, sid, number="+12025550111", path="/voice"):
    fields = {"CallSid": sid, "From": number}
    return client.post(path, data=fields, headers=signature(BASE + path, fields))


def admit(client, sid, number="+12025550111"):
    xml = ET.fromstring(post(client, sid, number).text)
    cr = xml.find("Connect/ConversationRelay")
    assert cr.get("applicationReconnect") == "true"
    assert cr.get("reportInputDuringAgentSpeech") == "any"
    assert cr.get("events") == "speaker-events"
    return {
        "type": "setup",
        "callSid": sid,
        "customParameters": {"ticket": cr.find("Parameter").get("value")},
    }


def connect(client):
    return client.websocket_connect("/ws", headers=signature("wss://example.org/ws"))


def line(ws, text=None):
    if text is not None:
        ws.send_json({"type": "prompt", "voicePrompt": text, "last": True})
    output = ""
    while True:
        data = ws.receive_json()
        assert data["type"] == "text"
        output += data["token"]
        if data["last"]:
            return output


def info(ws, name, value):
    ws.send_json({"type": "info", "name": name, "value": value})


def watch(client):
    return client.websocket_connect("/state", headers={"Authorization": f"Bearer {TOKEN}"})


def recv_state(observer, timeout=2.0):
    pool = ThreadPoolExecutor(max_workers=1)
    try:
        return pool.submit(observer.receive_json).result(timeout=timeout)
    finally:
        pool.shutdown(wait=False, cancel_futures=True)


def expect_states(observer, *expected, call_id=None):
    events = []
    for state in expected:
        ev = recv_state(observer)
        assert ev["state"] == state
        if state != "ended":
            assert "reason" not in ev
        if call_id is None:
            call_id = ev["id"]
        else:
            assert ev["id"] == call_id
        events.append(ev)
    return events


def played(ws):
    """Report that Twilio played the whole last reply."""
    info(ws, "agentSpeaking", True)
    info(ws, "agentSpeaking", False)


def saved(client):
    return client.app.state.director.memory.db.execute(
        "SELECT name, topic FROM profiles"
    ).fetchall()


def settings(tmp_path, **changes):
    values = {
        "public_base_url": BASE,
        "twilio_auth_token": SECRET,
        "memory_secret": "b" * 32,
        "state_token": TOKEN,
        "kill_switch": False,
        "database": str(tmp_path / "calls.sqlite"),
        "llm_profile": "fake",
    }
    return Settings(_env_file=None, **{**values, **changes})


@pytest.fixture
def client(tmp_path):
    class Slow:
        async def stream(self, direction, history):
            await asyncio.sleep(0.4)
            yield "STALE"

    with TestClient(create_app(settings(tmp_path), Slow())) as c:
        yield c


@pytest.fixture
def skip_time(monkeypatch):
    real, offset = time.monotonic, [0.0]
    monkeypatch.setattr(time, "monotonic", lambda: real() + offset[0])

    def skip(seconds):
        offset[0] += seconds

    return skip


def test_show_consent_on_relay(client):
    with connect(client) as ws:
        ws.send_json(admit(client, "CA-stage"))
        assert "virtual" in line(ws)
        assert "inside or" in line(ws, "Start the show")
        assert "camera" in line(ws, "outside")
        assert "save" in line(ws, "Jay")
        info(ws, "agentSpeaking", True)
        ws.send_json({"type": "interrupt", "utteranceUntilInterrupt": "Jay"})
        assert "next time" not in line(ws, "Yes")
        store = client.app.state.director.memory
        assert store.db.execute("SELECT * FROM shows").fetchall() == []
        assert "save" in line(ws, "Save the show")
        played(ws)
        assert "next time" in line(ws, "Yes")
        assert not saved(client)
    post(client, "CA-stage", path="/voice/after")
    with connect(client) as ws:
        ws.send_json(admit(client, "CA-return"))
        assert "EP cover" in line(ws)
        assert "badge" in line(ws, "Tell me more")
        assert "cleared" in line(ws, "Forget me")
        assert store.db.execute("SELECT * FROM shows").fetchall() == []


def test_story_on_relay(client):
    setup = admit(client, "CA-story")
    with connect(client) as ws:
        ws.send_json(setup)
        assert "virtual" in line(ws)
        assert "bridge" in line(ws, "What are you working on?")
        assert "CodeNest" in line(ws, "Yeah!")
        assert "Music was always" in line(ws, "Tell me more.")
        assert "bridge" in line(ws, "What's on your EP?")
        ws.send_json({"type": "interrupt", "utteranceUntilInterrupt": "Track three"})
        assert "CodeNest" not in line(ws, "Yes")
        assert not saved(client)
        assert "save" in line(ws, "My audition is tomorrow")
        played(ws)
        assert "next time" in line(ws, "Yes")
        assert saved(client)


def test_calls(client):
    setup = admit(client, "CA1")
    with connect(client) as ws:
        ws.send_json(setup)
        assert "virtual" in line(ws)
        ws.send_json({"type": "prompt", "voicePrompt": "Call me Wrong", "last": False})
        assert "Sam" in line(ws, "Call me Sam")
        assert "save" in line(ws, "My audition is tomorrow")
        played(ws)
        assert "ask" in line(ws, "Yes")
    assert post(client, "CA1", path="/voice/after").is_success
    for sid, number, expected in [
        ("CA2", "+12025550112", "virtual"),
        ("CA3", "+12025550111", "Sam, Levi here. How did your audition go?"),
    ]:
        setup = admit(client, sid, number)
        with connect(client) as ws:
            ws.send_json(setup)
            assert expected in line(ws)
        post(client, sid, path="/voice/after")
    row = client.app.state.director.memory.db.execute("select * from profiles").fetchone()
    assert row[1:] == ("Sam", "audition")
    assert "12025550111" not in row[0]


def test_reconnect_state_feed_and_recovery(client):
    setup = admit(client, "CA-reconnect-state")
    with client.websocket_connect(
        "/state", headers={"Authorization": f"Bearer {TOKEN}"}
    ) as observer:
        assert recv_state(observer) == {"type": "snapshot", "seq": 0, "calls": []}

        with connect(client) as ws:
            ws.send_json(setup)
            line(ws)
            assert "Ada" in line(ws, "Call me Ada")
            for expected in ("thinking", "sent", "thinking", "sent"):
                assert recv_state(observer)["state"] == expected
            # Send a caller turn handled by the slow model and drop before a reply is sent.
            ws.send_json({"type": "prompt", "voicePrompt": "I'm nervous", "last": True})
            thinking = recv_state(observer)
            assert thinking["state"] == "thinking"
            call_id = thinking["id"]

        disconnected = recv_state(observer)
        assert disconnected["state"] == "disconnected"
        assert disconnected["id"] == call_id

        with connect(client) as ws:
            ws.send_json({**setup, "connectionType": "reconnect"})
            kit = client.app.state.director.kit
            assert line(ws) in [kit.recovery, *kit.recovery_variants]
            resumed = recv_state(observer)
            assert resumed["state"] == "resumed"
            assert resumed["id"] == call_id
            for expected in ("thinking", "sent"):
                ev = recv_state(observer)
                assert ev["state"] == expected
                assert ev["id"] == call_id
            assert "Ada" in line(ws, "What's my name?")
            for expected in ("thinking", "sent"):
                ev = recv_state(observer)
                assert ev["state"] == expected
                assert ev["id"] == call_id

        disconnected_after = recv_state(observer)
        assert disconnected_after["state"] == "disconnected"
        assert disconnected_after["id"] == call_id
        assert post(client, "CA-reconnect-state", path="/voice/after").is_success
        ended = recv_state(observer)
        assert ended["state"] == "ended"
        assert ended["id"] == call_id


def test_reconnect_and_barge_in(client):
    setup = admit(client, "CA4")
    with client.websocket_connect(
        "/state", headers={"Authorization": f"Bearer {TOKEN}"}
    ) as observer:
        assert observer.receive_json()["type"] == "snapshot"
        with connect(client) as ws:
            ws.send_json(setup)
            line(ws)
            line(ws, "Call me Ada")
            ws.send_json({"type": "prompt", "voicePrompt": "I'm anxious", "last": True})
            events = [observer.receive_json() for _ in range(5)]
            assert events[-1]["state"] == "thinking"
            assert "Ada" not in str(events) and "CA4" not in str(events)
            ws.send_json({"type": "interrupt", "utteranceUntilInterrupt": ""})
            assert "virtual" in line(ws, "Are you human?")
            ws.send_json({"type": "prompt", "voicePrompt": "I'm nervous", "last": True})
            assert observer.receive_json()["state"] == "listening"
            for _ in range(3):
                ev = observer.receive_json()
            assert ev["state"] == "thinking"
        with connect(client) as ws:
            ws.send_json({**setup, "connectionType": "reconnect"})
            assert "orry" in line(ws)
            assert "Ada" in line(ws, "What's my name?")
            ws.send_json({"type": "error", "description": "sensitive provider details"})
            assert "orry" in line(ws)
            assert "signing off" in line(ws, "bye")
            assert ws.receive_json()["type"] == "end"


def test_admission(client):
    assert client.post("/voice", data={"CallSid": "X"}).status_code == 403
    for endpoint in ["/ws", "/state"]:
        with pytest.raises(WebSocketDisconnect), client.websocket_connect(endpoint):
            pass
    setup = admit(client, "CA7")
    with connect(client) as ws:
        ws.send_json({**setup, "customParameters": {"ticket": "wrong"}})
        with pytest.raises(WebSocketDisconnect):
            ws.receive_json()
    assert setup == admit(client, "CA7")
    admit(client, "CA8")
    admit(client, "CA9")
    assert "Reject" in post(client, "CA10").text


def test_anonymous(client):
    setup = admit(client, "CA11", "anonymous")
    with connect(client) as ws:
        ws.send_json(setup)
        line(ws)
        assert "save" not in line(ws, "Call me Ana, my exam is tomorrow")
        line(ws, "yes")
    assert client.app.state.director.memory.db.execute(
        "select count(*) from profiles"
    ).fetchone() == (0,)


def test_relay_error_clears_consent_and_repeated_failure_ends(client):
    with connect(client) as ws:
        ws.send_json(admit(client, "CA-retry"))
        line(ws)
        assert "save" in line(ws, "My audition is tomorrow.")
        ws.send_json({"type": "error", "description": "provider failure"})
        assert "orry" in line(ws)
        assert "next time" not in line(ws, "yes")
        ws.send_json({"type": "error"})
        line(ws)
        ws.send_json({"type": "error"})
        assert ws.receive_json()["type"] == "end"
    assert client.app.state.director.memory.db.execute(
        "SELECT count(*) FROM profiles"
    ).fetchone() == (0,)


def test_dtmf_and_playback(client):
    setup = admit(client, "CA-keypad")
    with connect(client) as ws:
        ws.send_json(setup)
        line(ws)
        ws.send_json({"type": "dtmf", "digit": "0"})
        assert "signing off" in line(ws)
        for value in (True, False):
            ws.send_json({"type": "info", "name": "agentSpeaking", "value": value})
        assert ws.receive_json()["type"] == "end"


def test_daily_limit_and_callback_cleanup(client):
    for i in range(6):
        sid = f"CA-daily-{i}"
        admit(client, sid)
        assert post(client, sid, path="/voice/after").is_success
    assert "Reject" in post(client, "CA-seven").text
    admit(client, "CA-other", "+12025550177")


def test_ended_reason_signoff(client):
    with watch(client) as observer:
        assert recv_state(observer)["type"] == "snapshot"
        setup = admit(client, "CA-reason-signoff")
        with connect(client) as ws:
            ws.send_json(setup)
            line(ws)
            ws.send_json({"type": "dtmf", "digit": "0"})
            assert "signing off" in line(ws)
            for value in (True, False):
                ws.send_json({"type": "info", "name": "agentSpeaking", "value": value})
            assert ws.receive_json()["type"] == "end"
        ended = expect_states(
            observer,
            "thinking",
            "sent",
            "thinking",
            "sent",
            "speaking",
            "listening",
            "ended",
        )[-1]
        assert ended["scene"] == "END"
        assert ended["reason"] == "signoff"


def test_ended_reason_hangup(client):
    with watch(client) as observer:
        assert recv_state(observer)["type"] == "snapshot"
        setup = admit(client, "CA-reason-hangup")
        with connect(client) as ws:
            ws.send_json(setup)
            line(ws)
        assert post(client, "CA-reason-hangup", path="/voice/after").is_success
        ended = expect_states(observer, "thinking", "sent", "disconnected", "ended")[-1]
        assert ended["scene"] == "END"
        assert ended["reason"] == "hangup"


def test_ended_reason_expired(client, monkeypatch):
    real_monotonic = time.monotonic
    offset = [0.0]
    monkeypatch.setattr(time, "monotonic", lambda: real_monotonic() + offset[0])

    with watch(client) as observer:
        assert recv_state(observer)["type"] == "snapshot"
        setup = admit(client, "CA-reason-expired")
        with connect(client) as ws:
            ws.send_json(setup)
            line(ws)
        # Advance past the 12-second reconnect window and trigger expire() via a new admission.
        offset[0] = 20.0
        admit(client, "CA-trigger-expire", "+12025550188")
        ended = expect_states(observer, "thinking", "sent", "disconnected", "ended")[-1]
        assert ended["scene"] == "END"
        assert ended["reason"] == "expired"
        post(client, "CA-trigger-expire", "+12025550188", path="/voice/after")


def test_ended_reason_relay_error(client):
    with watch(client) as observer:
        assert recv_state(observer)["type"] == "snapshot"
        with connect(client) as ws:
            ws.send_json(admit(client, "CA-reason-relay-error"))
            line(ws)
            ws.send_json({"type": "error"})
            line(ws)
            ws.send_json({"type": "error"})
            assert ws.receive_json()["type"] == "end"
        ended = expect_states(observer, "thinking", "sent", "thinking", "sent", "ended")[-1]
        assert ended["scene"] == "END"
        assert ended["reason"] == "relay_error"


def test_yes_before_the_question_is_played_saves_nothing(client):
    with connect(client) as ws:
        ws.send_json(admit(client, "CA-early-yes"))
        line(ws)
        played(ws)
        assert "save" in line(ws, "My audition is tomorrow")
        info(ws, "agentSpeaking", True)  # The question has started but not finished.
        assert "next time" not in line(ws, "Yes")
        assert saved(client) == []
        # Asking again and hearing the whole question still works.
        assert "save" in line(ws, "Please remember it")
        played(ws)
        assert "next time" in line(ws, "Yes")
    assert saved(client) == [("", "audition")]


def test_consent_without_speaker_events_needs_a_delay(client, skip_time):
    with connect(client) as ws:
        ws.send_json(admit(client, "CA-no-events"))
        line(ws)
        line(ws, "My audition is tomorrow")
        assert "next time" not in line(ws, "Yes")
        assert saved(client) == []
        line(ws, "Please remember it")
        skip_time(3)
        assert "next time" in line(ws, "Yes")
    assert saved(client) == [("", "audition")]


def test_long_answer_is_not_treated_as_silence(client, skip_time):
    with connect(client) as ws:
        ws.send_json(admit(client, "CA-long"))
        line(ws)
        info(ws, "clientSpeaking", True)
        for _ in range(3):
            skip_time(16)
            time.sleep(1.1)  # Give the one-second timer a chance to interrupt.
        info(ws, "clientSpeaking", False)
        # The next frame answers the caller. A nudge or sign-off would arrive first.
        assert "Sam" in line(ws, "Call me Sam")
        skip_time(16)
        assert "still with me" in line(ws)


def test_missing_speech_end_does_not_disable_the_silence_timer(client, skip_time):
    with connect(client) as ws:
        ws.send_json(admit(client, "CA-stuck"))
        line(ws)
        info(ws, "clientSpeaking", True)
        skip_time(61)
        time.sleep(1.1)
        skip_time(16)
        assert "still with me" in line(ws)


def test_live_time_limits_and_one_warning(client, skip_time):
    with connect(client) as ws:
        ws.send_json(admit(client, "CA-limits"))
        line(ws)
        skip_time(241)
        assert "one more minute" in line(ws)
        assert "save" in line(ws, "My audition is tomorrow")
        played(ws)
        time.sleep(1.1)  # The warning used to repeat here and drop the question.
        assert "next time" in line(ws, "Yes")
        skip_time(60)
        assert "signing off" in line(ws)
        played(ws)
        assert ws.receive_json()["type"] == "end"
    assert saved(client) == [("", "audition")]


def test_hard_limit_applies_while_the_caller_is_speaking(client, skip_time):
    with connect(client) as ws:
        ws.send_json(admit(client, "CA-hard"))
        line(ws)
        info(ws, "clientSpeaking", True)
        skip_time(301)
        assert "signing off" in line(ws)


@pytest.mark.parametrize("events", ["finishes", "never_stops", "never_starts"])
def test_signoff_waits_for_playback(client, monkeypatch, events):
    monkeypatch.setattr("levi.server.SIGNOFF_START", 0.3)
    monkeypatch.setattr("levi.server.SIGNOFF_FINISH", 1.2)
    with connect(client) as ws:
        ws.send_json(admit(client, "CA-signoff"))
        line(ws)
        assert "signing off" in line(ws, "Goodbye")
        began = time.monotonic()
        if events != "never_starts":
            info(ws, "agentSpeaking", True)
        if events == "finishes":
            time.sleep(0.7)
            info(ws, "agentSpeaking", False)
        assert ws.receive_json()["type"] == "end"
        waited = time.monotonic() - began
    low, high = {"finishes": (0.7, 1.3), "never_stops": (1.4, 3), "never_starts": (0.25, 1)}[events]
    assert low <= waited <= high


def test_kill_switch_refuses_calls_and_sockets(tmp_path):
    with TestClient(create_app(settings(tmp_path, kill_switch=True))) as c:
        assert c.get("/health").json()["voice_enabled"] is False
        assert "Reject" in post(c, "CA-off").text
        with pytest.raises(WebSocketDisconnect), connect(c):
            pass


def test_state_seq_monotonic_and_snapshot_baseline(client):
    with watch(client) as first:
        snap1 = recv_state(first)
        assert snap1 == {"type": "snapshot", "seq": 0, "calls": []}
        setup = admit(client, "CA-seq-base")
        with connect(client) as ws:
            ws.send_json(setup)
            line(ws)
            ev1 = recv_state(first)
            ev2 = recv_state(first)
            assert (ev1["state"], ev1["seq"]) == ("thinking", 1)
            assert (ev2["state"], ev2["seq"]) == ("sent", 2)

            with watch(client) as second:
                snap2 = recv_state(second)
                assert snap2["type"] == "snapshot"
                assert snap2["seq"] == 2
                assert len(snap2["calls"]) == 1
                assert "seq" not in snap2["calls"][0]

                info(ws, "agentSpeaking", True)
                for observer in (first, second):
                    ev3 = recv_state(observer)
                    assert (ev3["state"], ev3["seq"]) == ("speaking", 3)

        assert recv_state(first)["seq"] == 4
        assert post(client, "CA-seq-base", path="/voice/after").is_success
        ended = recv_state(first)
        assert (ended["state"], ended["reason"], ended["seq"]) == ("ended", "hangup", 5)


def test_state_update_during_the_snapshot_arrives_once(client, monkeypatch):
    real_task = asyncio.create_task
    paused, release = threading.Event(), threading.Event()

    def slow_stream(coro, **kwargs):
        if coro.__name__ != "stream":
            return real_task(coro, **kwargs)

        async def later():
            paused.set()
            while not release.is_set():
                await asyncio.sleep(0.01)
            await coro

        return real_task(later(), **kwargs)

    with connect(client) as ws:
        ws.send_json(admit(client, "CA-seq-race"))
        line(ws)
        monkeypatch.setattr(asyncio, "create_task", slow_stream)
        with watch(client) as observer:
            try:
                assert paused.wait(timeout=2.0)
                info(ws, "agentSpeaking", True)
                assert "Sam" in line(ws, "Call me Sam")
            finally:
                release.set()
            snapshot = recv_state(observer)
            assert (snapshot["seq"], snapshot["calls"][0]["state"]) == (2, "sent")
            after = [recv_state(observer) for _ in range(3)]
            assert [(e["seq"], e["state"]) for e in after] == [
                (3, "speaking"),
                (4, "thinking"),
                (5, "sent"),
            ]


def test_state_seq_detects_missed_updates_on_overflow(client, monkeypatch):
    real_send = WebSocket.send_json
    paused = threading.Event()
    release = threading.Event()
    blocked_once = False

    async def slow_send(self, data, mode="text"):
        nonlocal blocked_once
        if data.get("type") == "agent.state" and not blocked_once:
            blocked_once = True
            paused.set()
            while not release.is_set():
                await asyncio.sleep(0.01)
        await real_send(self, data, mode=mode)

    monkeypatch.setattr(WebSocket, "send_json", slow_send)

    with watch(client) as observer:
        assert recv_state(observer) == {"type": "snapshot", "seq": 0, "calls": []}
        setup = admit(client, "CA-seq-overflow")
        with connect(client) as ws:
            ws.send_json(setup)
            line(ws)
            assert paused.wait(timeout=2.0)
            try:
                # Queue capacity is 32; 36 more updates while send_json is blocked force drops.
                for _ in range(18):
                    played(ws)
                # Synchronize with /ws so all 36 speaker events are published before releasing /state.
                assert "Sam" in line(ws, "Call me Sam")
            finally:
                release.set()

            first_ev = recv_state(observer)
            second_ev = recv_state(observer)
            assert first_ev["seq"] == 1
            assert second_ev["seq"] > first_ev["seq"] + 1

            seqs = [second_ev["seq"]]
            while len(seqs) < 32:
                seqs.append(recv_state(observer)["seq"])
            assert seqs == list(range(second_ev["seq"], second_ev["seq"] + 32))

            with watch(client) as fresh:
                snap = recv_state(fresh)
                assert snap["type"] == "snapshot"
                assert snap["seq"] == seqs[-1]

        assert post(client, "CA-seq-overflow", path="/voice/after").is_success


@pytest.mark.parametrize(
    ("event", "state"),
    [
        ({"type": "dtmf", "digit": "0"}, "thinking"),
        ({"type": "error"}, "thinking"),
        ("silence", "thinking"),
        ({"type": "interrupt", "utteranceUntilInterrupt": ""}, "listening"),
    ],
    ids=["dtmf", "error", "timer", "interrupt"],
)
def test_idle_resumed_call_moves_on(client, skip_time, event, state):
    setup = admit(client, "CA-idle-resume")
    with watch(client) as observer:
        assert recv_state(observer)["type"] == "snapshot"
        with connect(client) as ws:
            ws.send_json(setup)
            line(ws)
            expect_states(observer, "thinking", "sent")
        expect_states(observer, "disconnected")
        with connect(client) as ws:
            ws.send_json({**setup, "connectionType": "reconnect"})
            expect_states(observer, "resumed")
            if event == "silence":
                skip_time(16)
            else:
                ws.send_json(event)
            expect_states(observer, state)


def test_wind_down_can_start_while_levi_is_speaking(client, skip_time):
    with watch(client) as observer:
        assert recv_state(observer)["type"] == "snapshot"
        with connect(client) as ws:
            ws.send_json(admit(client, "CA-speaking-cap"))
            line(ws)
            info(ws, "agentSpeaking", True)
            expect_states(observer, "thinking", "sent", "speaking")
            skip_time(241)
            assert "one more minute" in line(ws)
            expect_states(observer, "thinking", "sent")


def test_playback_start_during_a_slow_reply(client):
    with watch(client) as observer:
        assert recv_state(observer)["type"] == "snapshot"
        with connect(client) as ws:
            ws.send_json(admit(client, "CA-late-playback"))
            line(ws)
            ws.send_json({"type": "prompt", "voicePrompt": "I'm nervous", "last": True})
            expect_states(observer, "thinking", "sent", "thinking")
            info(ws, "agentSpeaking", True)
            expect_states(observer, "speaking", "sent")


@pytest.mark.parametrize("reason", ["hangup", "expired"])
def test_unopened_call_is_hidden_but_publishes_ended(client, skip_time, reason):
    admit(client, "CA-unopened")
    with watch(client) as observer:
        assert recv_state(observer) == {"type": "snapshot", "seq": 0, "calls": []}
        if reason == "hangup":
            post(client, "CA-unopened", path="/voice/after")
        else:
            skip_time(31)
            admit(client, "CA-sweep", "+12025550188")
        ended = recv_state(observer)
        assert (ended["state"], ended["scene"], ended["reason"]) == ("ended", "END", reason)


def test_relay_errors_during_signoff_keep_the_signoff_reason(client):
    with watch(client) as observer:
        assert recv_state(observer)["type"] == "snapshot"
        with connect(client) as ws:
            ws.send_json(admit(client, "CA-signoff-error"))
            line(ws)
            assert "signing off" in line(ws, "Goodbye")
            ws.send_json({"type": "error"})
            ws.send_json({"type": "error"})
            played(ws)
            assert ws.receive_json()["type"] == "end"
        ended = expect_states(
            observer,
            "thinking",
            "sent",
            "thinking",
            "sent",
            "speaking",
            "listening",
            "ended",
        )[-1]
        assert ended["scene"] == "END"
        assert ended["reason"] == "signoff"


def test_playback_and_interrupt_state_transitions(client):
    with watch(client) as observer:
        assert recv_state(observer) == {"type": "snapshot", "seq": 0, "calls": []}
        setup = admit(client, "CA-playback-interrupt")
        with connect(client) as ws:
            ws.send_json(setup)
            line(ws)
            thinking, _ = expect_states(observer, "thinking", "sent")
            call_id = thinking["id"]

            info(ws, "agentSpeaking", True)
            info(ws, "agentSpeaking", False)
            expect_states(observer, "speaking", "listening", call_id=call_id)

            assert "Sam" in line(ws, "Call me Sam")
            expect_states(observer, "thinking", "sent", call_id=call_id)

            ws.send_json({"type": "interrupt", "utteranceUntilInterrupt": ""})
            expect_states(observer, "listening", call_id=call_id)

            assert "Sam" in line(ws, "What's my name?")
            expect_states(observer, "thinking", "sent", call_id=call_id)

            info(ws, "agentSpeaking", True)
            expect_states(observer, "speaking", call_id=call_id)
            ws.send_json({"type": "interrupt", "utteranceUntilInterrupt": ""})
            expect_states(observer, "listening", call_id=call_id)

            assert "Sam" in line(ws, "What's my name?")
            expect_states(observer, "thinking", "sent", call_id=call_id)
            info(ws, "agentSpeaking", True)
            expect_states(observer, "speaking", call_id=call_id)
            assert "Sam" in line(ws, "What's my name?")
            expect_states(observer, "thinking", "sent", call_id=call_id)

            ws.send_json({"type": "error"})
            assert "orry" in line(ws)
            expect_states(observer, "thinking", "sent", call_id=call_id)

        expect_states(observer, "disconnected", call_id=call_id)
        assert post(client, "CA-playback-interrupt", path="/voice/after").is_success
        ended = expect_states(observer, "ended", call_id=call_id)[0]
        assert ended["reason"] == "hangup"


def test_disconnect_and_resumed_drop_state_transitions(client):
    with watch(client) as observer:
        assert recv_state(observer) == {"type": "snapshot", "seq": 0, "calls": []}
        setup = admit(client, "CA-disconnect-resumed")

        with connect(client) as ws:
            ws.send_json(setup)
            line(ws)
            thinking, _ = expect_states(observer, "thinking", "sent")
            call_id = thinking["id"]
            info(ws, "agentSpeaking", True)
            expect_states(observer, "speaking", call_id=call_id)
        expect_states(observer, "disconnected", call_id=call_id)

        with connect(client) as ws:
            ws.send_json({**setup, "connectionType": "reconnect"})
            expect_states(observer, "resumed", call_id=call_id)
            ws.send_json({"type": "interrupt", "utteranceUntilInterrupt": ""})
            expect_states(observer, "listening", call_id=call_id)
        expect_states(observer, "disconnected", call_id=call_id)

        with connect(client) as ws:
            ws.send_json({**setup, "connectionType": "reconnect"})
            expect_states(observer, "resumed", call_id=call_id)
            assert "Sam" in line(ws, "Call me Sam")
            expect_states(observer, "thinking", "sent", call_id=call_id)
        expect_states(observer, "disconnected", call_id=call_id)

        with connect(client) as ws:
            ws.send_json({**setup, "connectionType": "reconnect"})
            expect_states(observer, "resumed", call_id=call_id)
        expect_states(observer, "disconnected", call_id=call_id)

        assert post(client, "CA-disconnect-resumed", path="/voice/after").is_success
        ended = expect_states(observer, "ended", call_id=call_id)[0]
        assert ended["reason"] == "hangup"


def test_signoff_reconnect_state_transition(client, monkeypatch):
    monkeypatch.setattr("levi.server.SIGNOFF_START", 1.5)
    with watch(client) as observer:
        assert recv_state(observer) == {"type": "snapshot", "seq": 0, "calls": []}
        setup = admit(client, "CA-signoff-reconnect")

        with connect(client) as ws:
            ws.send_json(setup)
            line(ws)
            thinking, _ = expect_states(observer, "thinking", "sent")
            call_id = thinking["id"]
            ws.send_json({"type": "dtmf", "digit": "0"})
            assert "signing off" in line(ws)
            expect_states(observer, "thinking", "sent", call_id=call_id)
        expect_states(observer, "disconnected", call_id=call_id)

        with connect(client) as ws:
            ws.send_json({**setup, "connectionType": "reconnect"})
            expect_states(observer, "resumed", "thinking", "sent", call_id=call_id)
            assert "signing off" in line(ws)
            played(ws)
            assert ws.receive_json()["type"] == "end"
            ended = expect_states(observer, "speaking", "listening", "ended", call_id=call_id)[-1]
            assert ended["scene"] == "END"
            assert ended["reason"] == "signoff"


@pytest.mark.parametrize(
    ("mode", "expected"),
    [
        ("finishes", ("thinking", "sent", "speaking", "listening", "ended")),
        ("never_starts", ("thinking", "sent", "ended")),
        ("never_stops", ("thinking", "sent", "speaking", "ended")),
    ],
)
def test_signoff_state_transitions(client, monkeypatch, mode, expected):
    monkeypatch.setattr("levi.server.SIGNOFF_START", 0.15)
    monkeypatch.setattr("levi.server.SIGNOFF_FINISH", 0.25)
    with watch(client) as observer:
        assert recv_state(observer) == {"type": "snapshot", "seq": 0, "calls": []}
        setup = admit(client, f"CA-signoff-{mode}")
        with connect(client) as ws:
            ws.send_json(setup)
            line(ws)
            thinking, _ = expect_states(observer, "thinking", "sent")
            call_id = thinking["id"]

            ws.send_json({"type": "dtmf", "digit": "0"})
            assert "signing off" in line(ws)
            if mode == "finishes":
                played(ws)
            elif mode == "never_stops":
                info(ws, "agentSpeaking", True)
            assert ws.receive_json()["type"] == "end"

            ended = expect_states(observer, *expected, call_id=call_id)[-1]
            assert ended["scene"] == "END"
            assert ended["reason"] == "signoff"


def test_active_call_hangup_state_transition(client):
    with watch(client) as observer:
        assert recv_state(observer) == {"type": "snapshot", "seq": 0, "calls": []}
        setup = admit(client, "CA-active-hangup")
        with connect(client) as ws:
            ws.send_json(setup)
            line(ws)
            thinking, _ = expect_states(observer, "thinking", "sent")
            call_id = thinking["id"]

            assert post(client, "CA-active-hangup", path="/voice/after").is_success
            ended = expect_states(observer, "ended", call_id=call_id)[0]
            assert ended["scene"] == "END"
            assert ended["reason"] == "hangup"

        # Closing /ws after discard() must not publish a stray disconnected event.
        admit(client, "CA-active-hangup-check", "+12025550191")
        assert post(
            client, "CA-active-hangup-check", "+12025550191", path="/voice/after"
        ).is_success
        next_ev = recv_state(observer)
        assert next_ev["state"] == "ended"
        assert next_ev["id"] != call_id

    with watch(client) as observer:
        assert recv_state(observer) == {"type": "snapshot", "seq": next_ev["seq"], "calls": []}


def test_async_agent_speaking_from_listening_and_resumed(client):
    with watch(client) as observer:
        assert recv_state(observer) == {"type": "snapshot", "seq": 0, "calls": []}
        setup = admit(client, "CA-async-speaking")
        with connect(client) as ws:
            ws.send_json(setup)
            line(ws)
            thinking, _ = expect_states(observer, "thinking", "sent")
            call_id = thinking["id"]

            played(ws)
            expect_states(observer, "speaking", "listening", call_id=call_id)
            info(ws, "agentSpeaking", True)
            expect_states(observer, "speaking", call_id=call_id)
        expect_states(observer, "disconnected", call_id=call_id)

        with connect(client) as ws:
            ws.send_json({**setup, "connectionType": "reconnect"})
            expect_states(observer, "resumed", call_id=call_id)
            info(ws, "agentSpeaking", True)
            expect_states(observer, "speaking", call_id=call_id)
        expect_states(observer, "disconnected", call_id=call_id)

        assert post(client, "CA-async-speaking", path="/voice/after").is_success
        ended = expect_states(observer, "ended", call_id=call_id)[0]
        assert ended["reason"] == "hangup"


def test_thinking_reentry_cancels_inflight_reply(client):
    with watch(client) as observer:
        assert recv_state(observer) == {"type": "snapshot", "seq": 0, "calls": []}
        setup = admit(client, "CA-thinking-reentry")
        with connect(client) as ws:
            ws.send_json(setup)
            line(ws)
            thinking, _ = expect_states(observer, "thinking", "sent")
            call_id = thinking["id"]

            ws.send_json({"type": "prompt", "voicePrompt": "I'm nervous", "last": True})
            expect_states(observer, "thinking", call_id=call_id)

            ws.send_json({"type": "dtmf", "digit": "0"})
            reply = line(ws)
            assert "signing off" in reply
            assert "STALE" not in reply
            time.sleep(0.6)  # Long enough for an uncancelled reply to arrive.
            played(ws)
            assert ws.receive_json()["type"] == "end"

            ended = expect_states(
                observer,
                "thinking",
                "sent",
                "speaking",
                "listening",
                "ended",
                call_id=call_id,
            )[-1]
            assert ended["scene"] == "END"
            assert ended["reason"] == "signoff"


@pytest.mark.parametrize("event", ["prompt", "interrupt"])
def test_slow_reply_is_dropped_after_a_new_turn_or_interrupt(client, event):
    with watch(client) as observer:
        assert recv_state(observer)["type"] == "snapshot"
        with connect(client) as ws:
            ws.send_json(admit(client, f"CA-slow-{event}"))
            line(ws)
            ws.send_json({"type": "prompt", "voicePrompt": "I'm nervous", "last": True})
            expect_states(observer, "thinking", "sent", "thinking")
            if event == "prompt":
                assert "call you" in line(ws, "What's my name?")
                expect_states(observer, "thinking", "sent")
            else:
                ws.send_json({"type": "interrupt", "utteranceUntilInterrupt": ""})
                expect_states(observer, "listening")
            time.sleep(0.6)
            assert "husky" in line(ws, "Who's Blue?")
            expect_states(observer, "thinking", "sent")


def test_hangup_during_a_slow_reply_publishes_nothing_after_ended(client):
    with watch(client) as observer:
        assert recv_state(observer)["type"] == "snapshot"
        with connect(client) as ws:
            ws.send_json(admit(client, "CA-slow-hangup"))
            line(ws)
            ws.send_json({"type": "prompt", "voicePrompt": "I'm nervous", "last": True})
            expect_states(observer, "thinking", "sent", "thinking")
            assert post(client, "CA-slow-hangup", path="/voice/after").is_success
            ended = expect_states(observer, "ended")[0]
            assert ended["reason"] == "hangup"
            time.sleep(0.6)
        admit(client, "CA-next", "+12025550191")
        post(client, "CA-next", "+12025550191", path="/voice/after")
        assert expect_states(observer, "ended")[0]["id"] != ended["id"]


def test_double_interrupt_in_a_row(client):
    with watch(client) as observer:
        assert recv_state(observer) == {"type": "snapshot", "seq": 0, "calls": []}
        setup = admit(client, "CA-double-interrupt")
        with connect(client) as ws:
            ws.send_json(setup)
            line(ws)
            thinking, _ = expect_states(observer, "thinking", "sent")
            call_id = thinking["id"]

            info(ws, "agentSpeaking", True)
            expect_states(observer, "speaking", call_id=call_id)
            ws.send_json({"type": "interrupt", "utteranceUntilInterrupt": "Hey"})
            ws.send_json({"type": "interrupt", "utteranceUntilInterrupt": ""})
            expect_states(observer, "listening", "listening", call_id=call_id)

            # Interrupt two consecutive slow replies back-to-back; neither may leak later.
            ws.send_json({"type": "prompt", "voicePrompt": "I'm nervous", "last": True})
            expect_states(observer, "thinking", call_id=call_id)
            ws.send_json({"type": "interrupt", "utteranceUntilInterrupt": ""})
            expect_states(observer, "listening", call_id=call_id)

            ws.send_json({"type": "prompt", "voicePrompt": "I'm still anxious", "last": True})
            expect_states(observer, "thinking", call_id=call_id)
            ws.send_json({"type": "interrupt", "utteranceUntilInterrupt": ""})
            expect_states(observer, "listening", call_id=call_id)

            time.sleep(0.5)
            reply = line(ws, "Who's Blue?")
            assert "husky" in reply
            assert "STALE" not in reply
            expect_states(observer, "thinking", "sent", call_id=call_id)

        expect_states(observer, "disconnected", call_id=call_id)
        assert post(client, "CA-double-interrupt", path="/voice/after").is_success
        ended = expect_states(observer, "ended", call_id=call_id)[0]
        assert ended["reason"] == "hangup"


def test_silence_checkin_and_signoff_on_relay(client, skip_time):
    with watch(client) as observer:
        assert recv_state(observer) == {"type": "snapshot", "seq": 0, "calls": []}
        setup = admit(client, "CA-silence-full")
        with connect(client) as ws:
            ws.send_json(setup)
            line(ws)
            thinking, _ = expect_states(observer, "thinking", "sent")
            call_id = thinking["id"]
            played(ws)
            expect_states(observer, "speaking", "listening", call_id=call_id)

            skip_time(16)
            assert "still with me" in line(ws)
            expect_states(observer, "thinking", "sent", call_id=call_id)
            played(ws)
            expect_states(observer, "speaking", "listening", call_id=call_id)

            skip_time(16)
            assert "signing off" in line(ws)
            expect_states(observer, "thinking", "sent", call_id=call_id)
            played(ws)
            assert ws.receive_json()["type"] == "end"
            ended = expect_states(observer, "speaking", "listening", "ended", call_id=call_id)[-1]
            assert ended["scene"] == "END"
            assert ended["reason"] == "signoff"


def test_keypad_zero_while_speaking_signs_off(client):
    with watch(client) as observer:
        assert recv_state(observer) == {"type": "snapshot", "seq": 0, "calls": []}
        setup = admit(client, "CA-keypad-speaking")
        with connect(client) as ws:
            ws.send_json(setup)
            line(ws)
            thinking, _ = expect_states(observer, "thinking", "sent")
            call_id = thinking["id"]

            info(ws, "agentSpeaking", True)
            expect_states(observer, "speaking", call_id=call_id)

            ws.send_json({"type": "dtmf", "digit": "0"})
            assert "signing off" in line(ws)
            played(ws)
            assert ws.receive_json()["type"] == "end"
            ended = expect_states(
                observer,
                "thinking",
                "sent",
                "speaking",
                "listening",
                "ended",
                call_id=call_id,
            )[-1]
            assert ended["scene"] == "END"
            assert ended["reason"] == "signoff"


def test_hangup_mid_reply_then_immediate_redial(client):
    with watch(client) as observer:
        assert recv_state(observer) == {"type": "snapshot", "seq": 0, "calls": []}

        setup1 = admit(client, "CA-hangup-redial-1")
        with connect(client) as ws1:
            ws1.send_json(setup1)
            line(ws1)
            thinking, _ = expect_states(observer, "thinking", "sent")
            call1_id = thinking["id"]
            assert "Sam" in line(ws1, "Call me Sam")
            expect_states(observer, "thinking", "sent", call_id=call1_id)

            ws1.send_json({"type": "prompt", "voicePrompt": "I'm nervous", "last": True})
            expect_states(observer, "thinking", call_id=call1_id)
            assert post(client, "CA-hangup-redial-1", path="/voice/after").is_success
            ended1 = expect_states(observer, "ended", call_id=call1_id)[0]
            assert ended1["reason"] == "hangup"

            # Redial immediately while the old socket is still open and its slow model is in flight.
            setup2 = admit(client, "CA-hangup-redial-2")
            with connect(client) as ws2:
                ws2.send_json(setup2)
                greeting = line(ws2)
                assert "virtual" in greeting
                assert "Sam" not in greeting
                assert "STALE" not in greeting
                thinking2, _ = expect_states(observer, "thinking", "sent")
                call2_id = thinking2["id"]
                assert call2_id != call1_id

                # Wait past the 0.4 s slow stub to verify call 1 never contaminates call 2.
                time.sleep(0.5)
                reply = line(ws2, "Who's Blue?")
                assert "husky" in reply
                assert "STALE" not in reply
                expect_states(observer, "thinking", "sent", call_id=call2_id)

                ws2.send_json({"type": "dtmf", "digit": "0"})
                assert "signing off" in line(ws2)
                played(ws2)
                assert ws2.receive_json()["type"] == "end"
                ended2 = expect_states(
                    observer,
                    "thinking",
                    "sent",
                    "speaking",
                    "listening",
                    "ended",
                    call_id=call2_id,
                )[-1]
                assert ended2["reason"] == "signoff"
