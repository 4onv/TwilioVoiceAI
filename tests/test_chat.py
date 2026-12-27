import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from levi import chat
from levi.director import load_kit

PAGE = {"Origin": "http://127.0.0.1:5173"}


@pytest.fixture
def client():
    with TestClient(chat.create_app()) as c:
        yield c


def call(client, *lines, caller="ada"):
    replies = []
    with client.websocket_connect("/talk", headers=PAGE) as ws:
        ws.send_json({"caller": caller})
        replies.append(ws.receive_json())
        for text in lines:
            ws.send_json({"text": text})
            replies.append(ws.receive_json())
    return replies


def test_chat_ends_with_a_goodbye(client):
    hello, music, bye = call(client, "What are you working on?", "Goodbye")
    assert "virtual" in hello["text"] and not hello["ended"]
    assert "Static and Streetlights" in music["text"] and not music["ended"]
    assert "signing off" in bye["text"] and bye["ended"]


def test_levi_closes_the_socket_after_the_goodbye(client):
    with client.websocket_connect("/talk", headers=PAGE) as ws:
        ws.send_json({"caller": "ada"})
        ws.receive_json()
        ws.send_json({"text": "Goodbye"})
        assert ws.receive_json()["ended"]
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_json()
        assert closed.value.code == 1000


def test_calling_again_remembers_only_what_was_saved(client):
    replies = call(client, "Call me Ada", "My audition is tomorrow", "Yes, please")
    assert "save" in replies[2]["text"]
    assert "Ada, Levi here. How did your audition go?" in call(client)[0]["text"]
    assert "virtual" in call(client, caller="someone else")[0]["text"]

    call(client, "My exam is tomorrow", "No thanks", caller="jo")
    assert "exam" not in call(client, caller="jo")[0]["text"]


def test_forget_me(client):
    call(client, "Call me Ada", "My audition is tomorrow", "Yes")
    assert "cleared" in call(client, "Forget me")[1]["text"]
    assert "virtual" in call(client)[0]["text"]


def test_empty_message_keeps_the_chat_open(client):
    _, reply, blue = call(client, "   ", "Who's Blue?")
    assert "say that again" in reply["text"]
    assert "husky" in blue["text"] and not blue["ended"]


def test_new_greeting_shows_after_a_restart(monkeypatch):
    kit = load_kit().model_copy(update={"openers": ["New greeting."] * 2})
    monkeypatch.setattr(chat, "load_kit", lambda: kit)
    with TestClient(chat.create_app()) as c:
        assert "New greeting." in call(c)[0]["text"]


@pytest.mark.parametrize("headers", [{}, {"Origin": "https://example.org"}])
def test_other_sites_are_refused(client, headers):
    with pytest.raises(WebSocketDisconnect), client.websocket_connect("/talk", headers=headers):
        pass


@pytest.mark.parametrize("message", ["nope", "[]", "{}", '{"text": 5}'])
def test_bad_messages_close_the_chat(client, message):
    with client.websocket_connect("/talk", headers=PAGE) as ws:
        ws.send_json({"caller": "ada"})
        ws.receive_json()
        ws.send_text(message)
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_json()
        assert closed.value.code == 1008
