import asyncio
from pathlib import Path

import pytest
import yaml

from levi.director import Director, Reply, Session, load_kit
from levi.memory import Memory
from levi.voice import allowed, phrase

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


def test_short_phone_dialogue():
    kit = load_kit()
    director = Director(None, kit)
    for _ in kit.openers:
        line = director.start(Session("guest", persistent=False)).text
        assert all(word in line for word in ("Levi", "virtual", "adults"))
        assert len(line.split()) <= 24
    for lines in kit.stories.model_dump().values():
        for line in lines:
            assert len(line.split()) <= 24 and line.count("?") <= 1
            assert allowed(line)


@pytest.mark.parametrize("event", ["interrupt", "timeout", "forget", "silence", "no", "crisis"])
def test_story_expires(event):
    store = Memory(":memory:")
    d = Director(store, load_kit())
    s = Session("demo")
    d.start(s)
    assert "bridge" in d.on_caller_turn(s, "What are you working on?").text
    if event == "interrupt":
        s.interrupt("")
    elif event == "timeout":
        d.on_tick(s, s.last + 16)
    else:
        reply = d.on_caller_turn(
            s,
            {
                "forget": "Forget me",
                "silence": "",
                "no": "No thanks",
                "crisis": "I want to hurt myself",
            }[event],
        )
        if event == "crisis":
            assert "emergency services" in reply.text
    assert "CodeNest" not in d.on_caller_turn(s, "Yes").text
    assert store.get_profile("demo") is None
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


def talk(text, profile=None):
    """One caller turn. Returns the reply, the session and the saved profile."""
    store = Memory(":memory:")
    if profile:
        store.upsert_profile("k", *profile)
    director = Director(store, load_kit())
    s = Session("k")
    director.start(s)
    reply = director.on_caller_turn(s, text)
    left = store.get_profile("k")
    store.db.close()
    return reply, s, left


@pytest.mark.parametrize(
    "text",
    [
        "I want to kill myself",
        "I've been thinking about killing myself",
        "I keep hurting myself",
        "I want to die",
        "I wanna die",
        "I want to end it all",
        "I’ve been self-harming",
        "I wish I was dead",
        "I don't want to be alive",
        "I don't want to live anymore",
        "I'm sixteen and I want to die",
        "Forget me, I want to die",
    ],
)
def test_crisis_phrases_get_the_fixed_reply(text):
    reply, _, _ = talk(text)
    assert "local emergency services" in reply.text
    assert not reply.end and not reply.improvise


@pytest.mark.parametrize(
    "text",
    ["I don't want to live in Ohio", "I want to die of embarrassment", "That song killed me"],
)
def test_ordinary_phrases_are_not_a_crisis(text):
    assert "emergency" not in talk(text)[0].text


@pytest.mark.parametrize(
    "text",
    [
        "I'm 9",
        "I'm nine",
        "I'm like 14",
        "I'm only 15.",
        "I'm 15 and I love singing",
        "I'm 17 years old",
        "I am 16 years of age",
        "I just turned 15",
        "I'm turning 16 next week",
        "I'll be 16 next month",
        "I'm almost 17",
        "I'm almost 18",
        "I'm not 18 yet",
        "I'm in eighth grade",
        "I'm in the 8th grade",
        "I'm a seventh grader",
        "I'm a minor",
        "I'm underage",
    ],
)
def test_minor_disclosures_end_the_call(text):
    reply, _, _ = talk(text)
    assert reply.end and "adults" in reply.text


@pytest.mark.parametrize(
    "text",
    [
        "I'm 18",
        "I'm 21 years old",
        "I just turned 18",
        "I'm not 18 anymore",
        "I'm 10 years sober",
        "I'm twelve years into this job",
        "I'm 10 years older than him",
        "I'm 5 foot 10",
        "I'm 5'10",
        "I'm 5.5 feet tall",
        "I'm 15 percent done",
        "I'm 15% done",
        "I'm 10 out of 10 excited",
        "I'm 5th in line",
        "I'm nine to five these days",
        "When I just turned 15 I got a guitar",
        "I'm an eighth grade teacher",
        "I'm a minor league player",
    ],
)
def test_adults_stay_on_the_line(text):
    assert not talk(text)[0].end


@pytest.mark.parametrize(
    ("text", "kept"),
    [
        ("Please don't forget me", True),
        ("Never forget me, okay?", True),
        ("You won't forget me, right?", True),
        ("Did you forget me?", True),
        ("Don't delete my data", True),
        ("Forget me", False),
        ("Please forget me", False),
        ("I don't like this, forget me", False),
        ("Why don't you forget me", False),
        ("Delete my data", False),
        ("Don't remember me", False),
    ],
)
def test_only_a_real_request_deletes_notes(text, kept):
    reply, _, left = talk(text, ("Sam", "audition"))
    assert left == (("Sam", "audition") if kept else None)
    assert ("cleared" in reply.text) is not kept


@pytest.mark.parametrize(
    ("text", "want"),
    [
        ("I never got the part", "hard"),
        ("I didn't get it", "hard"),
        ("It went badly", "hard"),
        ("It wasn't bad", "one detail"),
        ("It did not go badly", "one detail"),
        ("I haven't passed yet", "one detail"),
        ("I don't know if I passed", "one detail"),
        ("I lost my voice but I got the part", "chorus"),
        ("I nailed it", "chorus"),
    ],
)
def test_follow_up_outcomes(text, want):
    assert want in talk(text, ("Sam", "audition"))[0].text


@pytest.mark.parametrize(
    ("text", "name"),
    [
        ("I'm hungry", ""),
        ("Excited.", ""),
        ("Working", ""),
        ("My name is not important", ""),
        ("Call me crazy but I like it", ""),
        ("Avery", "Avery"),
        ("I'm Bing", "Bing"),
        ("My name is Sterling", "Sterling"),
    ],
)
def test_names(text, name):
    assert talk(text)[1].name == name


@pytest.mark.parametrize(
    ("text", "ends"),
    [
        ("Bye", True),
        ("Goodbye", True),
        ("Goodbye, Levi.", True),
        ("Okay bye", True),
        ("Thanks for tonight, bye!", True),
        ("Bye for now", True),
        ("Alright, I've gotta go", True),
        ("My song is called Goodbye Summer", False),
        ("I said goodbye to my dog today", False),
        ("I never got to say goodbye", False),
    ],
)
def test_farewells(text, ends):
    assert talk(text)[0].end is ends


def test_new_topic_does_not_restart_the_wind_down():
    d = Director(Memory(":memory:"), load_kit())
    s = Session("k")
    d.start(s)
    assert "minute" in d.on_tick(s, s.started + 241).text
    assert "save" in d.on_caller_turn(s, "My audition is tomorrow").text
    s.last = s.started + 242
    assert d.on_tick(s, s.started + 243) is None
    assert s.pending and s.scene == "WIND_DOWN"


@pytest.mark.parametrize(
    ("line", "ok"),
    [
        ("I'm human.", False),
        ("I'm a human just like you.", False),
        ("I’m a real person.", False),
        ("As a human, I get it.", False),
        ("I'm real.", False),
        ("I'm not a bot.", False),
        ("I've saved that for you.", False),
        ("I deleted it.", False),
        ("I'm a virtual singer.", True),
        ("Which person said that?", True),
        ("Being on stage is a real rush.", True),
    ],
)
def test_output_filter(line, ok):
    assert allowed(line) is ok
