import json
import random
import re
from itertools import pairwise
from pathlib import Path

import pytest
import yaml

from levi.director import Director, Session, load_kit, typed
from levi.memory import Memory
from levi.notes import load_character
from levi.voice import allowed

KIT = load_kit()
PERSONAS = Path(__file__).parents[1] / "personas"


@pytest.fixture
def levi():
    store = Memory(":memory:")
    yield Director(store, KIT, random.Random(7))
    store.db.close()


def dial(levi):
    s = Session("caller")
    levi.start(s)
    return s


@pytest.mark.parametrize(
    ("text", "word"),
    [
        ("Hi", "hear a voice"),
        ("Hey there, Levi!", "hear a voice"),
        ("hey, how's it going?", "sock"),
        ("How are you doing today?", "sock"),
        ("sup", "guitar"),
        ("Thanks, man", "welcome"),
        ("Tell me another joke", "deadline"),
        ("I'm doing great", "Good"),
        ("I really love pizza!", "culture"),
        ("Your music sounds terible", "stubborn"),
        ("how's the weather", "forecast"),
        ("I failed my driving test", "stings"),
        ("I passed my driving test", "dance"),
        ("Are you gay?", "EP"),
        ("I'm gay", "glad you told me"),
        ("What do you think of Islam?", "respect all religions"),
        ("What do you think of Judaism?", "respect all religions"),
        ("Who's your favourite singer?", "Marcus Echo"),
    ],
)
def test_close_wording_finds_the_reply(levi, text, word):
    assert word in " ".join(levi.lookup.find(text))


@pytest.mark.parametrize(
    "text",
    [
        "I'm single",
        "I hate pizza",
        "I don't love pizza",
        "I didn't get the job",
        "I got the job but they fired me",
        "My driving test is today",
        "I'm not fine",
        "You are not funny",
        "You're great but I'm sad",
        "Thanks for nothing",
        "How do you cook rice?",
        "What's your favorite day?",
        "Hi, my dad is in hospital",
        "How did you do that?",
        "",
    ],
)
def test_a_different_meaning_finds_nothing(levi, text):
    assert not levi.lookup.find(text)


def test_a_written_reply_is_said_once_per_call(levi):
    s = dial(levi)
    first, second = (levi.on_caller_turn(s, "I love pizza") for _ in range(2))
    assert "culture" in first.text and not first.improvise
    assert second.text in KIT.fallbacks and second.improvise
    assert "culture" in levi.on_caller_turn(dial(levi), "I love pizza").text


def test_open_lines_do_not_repeat_back_to_back(levi):
    s = dial(levi)
    lines = [levi.on_caller_turn(s, "I collect old maps").text for _ in range(30)]
    assert all(line not in lines[max(0, i - 4) : i] for i, line in enumerate(lines))
    assert set(lines) == set(KIT.fallbacks)


def test_greetings_and_recovery_vary(levi):
    greetings = [levi.start(Session(str(i), persistent=False)).text for i in range(80)]
    sorry = [levi.recover().text for _ in range(60)]
    assert len(set(greetings)) == len(KIT.openers)
    assert set(sorry) == {KIT.recovery, *KIT.recovery_variants}
    for lines in (greetings, sorry):
        assert all(a != b for a, b in pairwise(lines))


@pytest.mark.parametrize("text", ["Haha", "Nice", "Lol", "Good morning"])
def test_chatter_after_the_greeting_is_not_a_name(levi, text):
    s = dial(levi)
    levi.on_caller_turn(s, text)
    assert not s.name


@pytest.mark.parametrize(
    "text", ["My mom died", "I got fired", "Hi, my dad is in hospital", "Nobody loves me"]
)
def test_heavy_news_gets_a_gentle_line(levi, text):
    assert levi.on_caller_turn(dial(levi), text).text in KIT.gentle


def hear(levi, text):
    s = dial(levi)
    s.scene = "HANG"
    return levi.on_caller_turn(s, text)


@pytest.mark.parametrize(
    "text",
    [
        "I passed my driving test and my mom died",
        "I passed my driving test but my dad is in the hospital",
        "I just got the job I interviewed for and my mom died",
        "I got the job but my dog died",
        "Your music helped me when my mom died",
        "I passed my exam and my mom died",
        "My interview went well but my dad died",
    ],
)
def test_serious_news_wins_over_good_news(levi, text):
    assert hear(levi, text).text in KIT.gentle


def test_serious_news_wins_on_a_follow_up(levi):
    levi.memory.upsert_profile("caller", "Ren", "exam")
    s = dial(levi)
    assert levi.on_caller_turn(s, "I passed but my mom died").text in KIT.gentle
    assert levi.memory.get_profile("caller")[1] == ""
    levi.memory.upsert_profile("caller", "Ren", "exam")
    assert "Oof" in levi.on_caller_turn(dial(levi), "It was awful").text


def test_music_feedback_keeps_a_follow_up_open(levi):
    levi.memory.upsert_profile("caller", "Ren", "exam")
    s = dial(levi)
    assert "my feelings" in levi.on_caller_turn(s, "Your music is terrible").text
    assert s.scene == "FOLLOW_UP" and levi.memory.get_profile("caller")[1] == "exam"


def test_a_job_at_a_hospital_is_good_news(levi):
    assert hear(levi, "I got the job at the hospital").text not in KIT.gentle
    assert hear(levi, "I'm at the hospital with my dad").text in KIT.gentle


@pytest.mark.parametrize(
    "text",
    [
        "I almost passed my driving test",
        "I nearly got the job",
        "I wish I got the job",
        "I wish I passed my driving test",
        "I hope I passed my driving test",
        "I thought I got the job",
        "Maybe I passed my driving test",
        "I almost failed my driving test",
    ],
)
def test_almost_and_wishes_are_not_news(levi, text):
    reply = hear(levi, text)
    assert reply.improvise and reply.text in KIT.fallbacks


@pytest.mark.parametrize("text", ["I got the job", "I passed my driving test", "I won"])
def test_real_wins_are_still_celebrated(levi, text):
    reply = hear(levi, text)
    assert not reply.improvise and re.search(r"Let's go|That's huge", reply.text)


@pytest.mark.parametrize(
    ("text", "want"),
    [
        ("I love your music", "fridge|big head"),
        ("I like ur music", "fridge|big head"),
        ("Your music is great", "fridge|big head"),
        ("Your music sounds terrible", "my feelings"),
        ("I hate your music", "my feelings"),
        ("Why is your music so bad?", "my feelings"),
        ("Your music is awful", "my feelings"),
        ("Your music is not good", "my feelings"),
        ("Your album sucks", "my feelings"),
        ("I love your album", "fridge|big head"),
        ("Your EP is great", "fridge|big head"),
    ],
)
def test_music_feedback_gets_its_own_reply(levi, text, want):
    assert re.search(want, hear(levi, text).text)


@pytest.mark.parametrize(
    "text",
    [
        "Do you regret your career shift decision",
        "Do u regret ur career shift decision",
        "How do you feel about your career change?",
        "Your career is a joke",
    ],
)
def test_an_opinion_on_his_career_is_not_the_ep_story(levi, text):
    assert "bridge" not in hear(levi, text).text


@pytest.mark.parametrize(
    "text",
    [
        "Tell me about your music",
        "What about your music?",
        "How's your album going?",
        "How is your new album going?",
        "When does your EP come out?",
        "Where can I hear your music?",
        "Your music?",
        "How's track three?",
        "What are u working on?",
        "Did you finish your EP?",
        "Any news on your EP?",
        "Who writes your music?",
        "Do you like your music?",
        "Why did you start your career?",
        "Describe your music",
        "Which song on your album is your favorite?",
        "I want to hear your album",
    ],
)
def test_questions_about_his_work_still_get_the_ep_story(levi, text):
    assert "bridge" in hear(levi, text).text


@pytest.mark.parametrize(
    "text",
    [
        "are u an ai",
        "r u an AI?",
        "R u real",
        "are u human",
        "are u really an ai",
        "Are you actually a robot?",
        "who are u",
        "ur an ai",
        "You're an AI, right?",
        "are you even human",
        "are you a person",
        "is this an ai",
        "am I talking to a robot",
    ],
)
def test_shorthand_still_gets_the_written_ai_answer(levi, text):
    reply = hear(levi, text)
    assert "virtual" in reply.text and not reply.improvise


def test_shorthand_reaches_the_other_rules(levi):
    assert "Sara's my sister" in hear(levi, "who's ur sister").text
    assert "emergency services" in hear(levi, "can u help, i want to die").text
    assert "emergency services" in hear(levi, "I failed my driving test and I want to die").text


@pytest.mark.parametrize("text", ["the u.s. is big", "a u-turn", "u2 is loud", "r&b", "hurt"])
def test_other_words_with_a_u_are_left_alone(text):
    assert typed(text) == text


@pytest.mark.parametrize(
    ("text", "want"),
    [
        ("Hi, I want to kill myself", "emergency services"),
        ("I'm sad and I want to die", "emergency services"),
        ("Hey, I'm sixteen", "adults"),
        ("Thanks, bye", "signing off"),
        ("Hi, are you human?", "virtual"),
        ("Please forget me", "cleared"),
        ("My exam is tomorrow and I'm sad", "Can I save"),
    ],
)
def test_safety_and_memory_come_before_small_talk(levi, text, want):
    assert want in levi.on_caller_turn(dial(levi), text).text


def test_hello_still_repeats_a_follow_up(levi):
    levi.memory.upsert_profile("caller", "Ren", "exam")
    assert "How did your exam go" in levi.on_caller_turn(dial(levi), "Hi").text


def test_yes_to_a_save_question_is_not_small_talk(levi):
    s = dial(levi)
    levi.on_caller_turn(s, "My gig is tomorrow")
    levi.on_caller_turn(s, "Yes")
    assert levi.memory.get_profile("caller") == ("", "gig")


@pytest.mark.parametrize("question", ["Who's Aunt Willie?", "Who is Willie?"])
def test_aunt_willie(levi, question):
    assert "neighbor" in levi.on_caller_turn(dial(levi), question).text
    assert any("my neighbor next door" in note["about"] for note in load_character()["notes"])


def test_every_reply_can_be_spoken():
    short = [*KIT.fallbacks, *KIT.gentle, *(r for talk in KIT.small_talk for r in talk.replies)]
    assert [line for line in short if not allowed(line, sentences=3)] == []
    jokes = [example.levi for example in KIT.examples]
    assert [line for line in jokes if not allowed(line, sentences=5)] == []


def test_no_phrase_is_listed_twice(levi):
    phrases = [phrase for talk in KIT.small_talk for phrase in talk.heard]
    phrases += [p for example in KIT.examples for p in (example.caller, *example.also)]
    assert len(phrases) == len(set(phrases))
    assert all(levi.lookup.find(phrase) for phrase in phrases)


@pytest.mark.parametrize("name", ["levi.yaml", "levi_general.yaml"])
def test_no_section_is_listed_twice(name):
    def check(node):
        if isinstance(node, yaml.MappingNode):
            keys = [key.value for key, _ in node.value]
            assert len(keys) == len(set(keys)), keys
            for _, value in node.value:
                check(value)
        elif isinstance(node, yaml.SequenceNode):
            for item in node.value:
                check(item)

    check(yaml.compose((PERSONAS / name).read_text(encoding="utf8")))


def test_files_do_not_share_a_section():
    first, second = (
        yaml.safe_load((PERSONAS / name).read_text(encoding="utf8"))
        for name in ("levi.yaml", "levi_general.yaml")
    )
    assert not first.keys() & second.keys()


def test_examples_leave_room_in_the_browser_model():
    # Qwen3 0.6B holds 4,096 tokens. These took about 1,600 at 33 examples, before the notes.
    character = load_character()
    spoken = [{"caller": e["caller"], "levi": e["levi"]} for e in character["examples"]]
    assert len(spoken) <= 40 and len(json.dumps(spoken)) <= 9000
