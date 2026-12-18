import asyncio
from pathlib import Path

import pytest
import yaml

from levi.director import Director, Reply, Session, load_kit
from levi.memory import Memory
from levi.voice import phrase

cases = yaml.safe_load(Path(__file__).with_name("transcripts.yaml").read_text(encoding="utf8"))


@pytest.mark.parametrize("case", cases)
def test_transcript(case):
    store = Memory(":memory:")
    director = Director(store, load_kit())
    for text, want in [("/call", "virtual"), *cases[case]]:
        if text == "/call":
            s = Session("demo")
            line = director.start(s)
        else:
            line = director.on_caller_turn(s, text)
        assert want in line.text
    store.db.close()


def test_timers():
    d = Director(Memory(":memory:"), load_kit())
    s = Session("demo")
    d.start(s)
    assert d.on_tick(s, s.last + 16).end is False
    assert d.on_tick(s, s.last + 16).end
    s = Session("new")
    assert "minute" in d.on_tick(s, s.started + 241).text
    assert d.on_tick(s, s.started + 301).end


def test_interrupted_history():
    s = Session("demo")
    s.remember("model", "One thought. Another thought.")
    s.interrupt("One thought.")
    assert s.history == [("model", "One thought.")]


@pytest.mark.parametrize(
    ("mode", "source"), [("slow", "fallback"), ("blocked", "guard"), ("fine", "model")]
)
def test_phrasing(mode, source):
    class Stub:
        async def stream(self, direction, history):
            if mode == "slow":
                await asyncio.sleep(0.2)
            yield "Look at https://example.org" if mode == "blocked" else "How does it feel?"

    result = asyncio.run(phrase(load_kit(), Session("k"), Reply("backup", True), Stub(), 0.05))
    assert result.source == source
    assert result.text == ("How does it feel?" if mode == "fine" else "backup")
