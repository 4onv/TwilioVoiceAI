import asyncio
import json
import sqlite3

import httpx
import pytest

from levi.config import Settings
from levi.director import Director, Reply, Session, load_kit
from levi.memory import Memory
from levi.preflight import CheckFailed, configuration, model_check
from levi.voice import Gemini, phrase


def test_storage_failure_no_false_confirmation(tmp_path):
    db = Memory(str(tmp_path / "failed.sqlite"))
    d = Director(db, load_kit())
    s = Session("key")
    d.start(s)
    d.on_caller_turn(s, "I have an audition")
    db.db.execute("PRAGMA query_only = 1")
    assert "couldn't save" in d.on_caller_turn(s, "yes").text
    assert db.get_profile(s.key) is None
    db.db.execute("PRAGMA query_only = 0")
    d.on_caller_turn(s, "Please remember it")
    assert "next time" in d.on_caller_turn(s, "yes").text
    db.db.close()
    with sqlite3.connect(tmp_path / "failed.sqlite") as reopened:
        assert reopened.execute("SELECT topic FROM profiles").fetchone() == ("audition",)
    reopened.close()


def test_withdraw_interrupted_save():
    db = Memory(":memory:")
    d = Director(db, load_kit())
    s = Session("test")
    d.start(s)
    assert "save" in d.on_caller_turn(s, "My exam is tomorrow").text
    s.interrupt("Can I")
    d.on_caller_turn(s, "yes")
    assert db.get_profile(s.key) is None
    db.db.close()


def test_gemini_transport():
    def respond(request):
        assert request.headers["x-goog-api-key"] == "fixture"
        assert request.url.params["alt"] == "sse"
        body = json.loads(request.content)
        assert body["contents"][-1]["role"] == "user"
        assert "Levi" in body["systemInstruction"]["parts"][0]["text"]
        assert [entry["role"] for entry in body["contents"]] == ["user"]

        def chunk(value):
            return (
                "data: "
                + json.dumps({"candidates": [{"content": {"parts": [{"text": value}]}}]})
                + "\n\n"
            )

        return httpx.Response(
            200,
            text=chunk("Was it ")
            + chunk("worth it?")
            + 'data: {"candidates":[{"finishReason":"STOP"}]}\n\n',
        )

    async def check():
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            s = Session("test")
            s.remember("model", "Hi there.")
            s.remember("model", "What happened?")
            s.remember("user", "I tried it.")
            out = await phrase(
                load_kit(), s, Reply("fallback", True), Gemini(client, "fixture", "fixture")
            )
            assert out.text == "Was it worth it?"
            assert out.first_ms is not None

    asyncio.run(check())


def test_disabled_preflight():
    with pytest.raises(CheckFailed, match="KILL_SWITCH"):
        configuration(Settings(_env_file=None, kill_switch=True, llm_profile="fake"))


@pytest.mark.parametrize("finish", ["STOP", "SAFETY", "MAX_TOKENS"])
def test_preflight_rejects_incomplete_generation(finish, capsys):
    cfg = Settings(
        _env_file=None,
        llm_profile="dev",
        gemini_api_key="do-not-print",
        gemini_model="test",
        kill_switch=True,
    )

    def respond(request):
        candidate = {
            "content": {"parts": [{"text": "What is the opening line?"}]},
            "finishReason": finish,
        }
        return httpx.Response(200, text="data: " + json.dumps({"candidates": [candidate]}) + "\n\n")

    async def check():
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            if finish == "STOP":
                await model_check(cfg, client)
            else:
                with pytest.raises(CheckFailed, match="fallback"):
                    await model_check(cfg, client)

    asyncio.run(check())
    assert "do-not-print" not in capsys.readouterr().out


@pytest.mark.parametrize("ending", ["", 'data: {"candidates":[{"content":{}}]}\n\n'])
def test_cut_off_generation_is_not_spoken(ending):
    chunk = {"candidates": [{"content": {"parts": [{"text": "What did you mean by the"}]}}]}

    def respond(request):
        return httpx.Response(200, text="data: " + json.dumps(chunk) + "\n\n" + ending)

    async def check():
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            s = Session("test")
            s.remember("user", "Hi.")
            out = await phrase(load_kit(), s, Reply("backup", True), Gemini(client, "m", "k"))
            assert (out.text, out.source) == ("backup", "fallback")

    asyncio.run(check())
