import asyncio
from xml.etree import ElementTree as ET

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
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


@pytest.fixture
def client(tmp_path):
    class Slow:
        async def stream(self, direction, history):
            await asyncio.sleep(0.4)
            yield "STALE"

    cfg = Settings(
        _env_file=None,
        public_base_url=BASE,
        twilio_auth_token=SECRET,
        memory_secret="b" * 32,
        state_token=TOKEN,
        kill_switch=False,
        database=str(tmp_path / "calls.sqlite"),
        llm_profile="fake",
    )
    with TestClient(create_app(cfg, Slow())) as c:
        yield c


def test_calls(client):
    setup = admit(client, "CA1")
    with connect(client) as ws:
        ws.send_json(setup)
        assert "virtual" in line(ws)
        ws.send_json({"type": "prompt", "voicePrompt": "Call me Wrong", "last": False})
        assert "Sam" in line(ws, "Call me Sam")
        assert "save" in line(ws, "My audition is tomorrow")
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
            assert "again" in line(ws)
            assert "Ada" in line(ws, "What's my name?")
            ws.send_json({"type": "error", "description": "sensitive provider details"})
            assert "again" in line(ws)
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
