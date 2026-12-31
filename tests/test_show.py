import sqlite3

import pytest

from levi.director import Director, Session, load_kit
from levi.memory import Memory
from levi.show import choose, unclear_choice


@pytest.fixture
def director(tmp_path):
    store = Memory(str(tmp_path / "calls.sqlite"))
    try:
        yield Director(store, load_kit())
    finally:
        store.db.close()


def play(d, s, *turns):
    for text in turns:
        response = d.on_caller_turn(s, text)
        assert not response.improvise
    return response.text


@pytest.mark.parametrize(
    ("venue", "decision", "key", "news"),
    [
        ("indoors", "tell the story", "flop", "front row"),
        ("first", "the dog", "blue", "fan letter"),
        ("street", "your sister", "sara", "video"),
        ("outside", "the second one", "jay", "EP cover"),
    ],
)
def test_ending_survives_restart_only_for_its_caller(
    director, tmp_path, venue, decision, key, news
):
    s = Session("one")
    director.start(s)
    play(director, s, "Call me Jo", "start the show", venue, decision)
    assert s.pending == "show" and not director.memory.get_show(s.key)
    assert "next time" in play(director, s, "Yes")
    with sqlite3.connect(tmp_path / "calls.sqlite") as check:
        assert check.execute("SELECT * FROM shows").fetchall() == [("one", key)]
        assert check.execute("SELECT * FROM profiles").fetchall() == []
    check.close()
    reopened = Memory(str(tmp_path / "calls.sqlite"))
    try:
        redial = Director(reopened, load_kit())
        assert news not in redial.start(Session("other")).text
        back = Session(s.key)
        assert news in redial.start(back).text
        assert play(redial, back, "yes") == redial.kit.show.endings[key].after
        play(redial, back, "forget me")
        assert not director.memory.get_show(s.key)
    finally:
        reopened.db.close()


def test_overwrite_needs_new_consent(director):
    s = Session("same")
    director.memory.save_show(s.key, "sara")
    director.start(s)
    assert "replace" in play(director, s, "start the show", "stay", "Blue")
    play(director, s, "No")
    assert director.memory.get_show(s.key) == "sara"
    play(director, s, "save the show", "yes")
    assert director.memory.get_show(s.key) == "blue"


def test_anonymous_can_finish_without_writing(director):
    s = Session("guest", persistent=False)
    director.start(s)
    assert "can't save" in play(director, s, "open mic", "outside", "Jay")
    assert not s.pending
    director.on_caller_turn(s, "yes")
    assert not director.memory.get_show(s.key)


def test_failed_save_and_atomic_forget(director):
    store = director.memory
    store.upsert_profile("test", "Jo", "gig")
    store.save_show("test", "jay")
    s = Session("test")
    director.start(s)
    store.db.execute("PRAGMA query_only = 1")
    assert "couldn't save" in play(director, s, "open mic", "outside", "Sara", "Yes")
    store.db.execute("PRAGMA query_only = 0")
    store.db.execute(
        "CREATE TRIGGER fail BEFORE DELETE ON shows BEGIN SELECT RAISE(ABORT,'busy'); END"
    )
    assert "couldn't erase" in play(director, s, "forget me")
    assert store.get_profile(s.key) == ("Jo", "gig")
    assert store.get_show(s.key) == "jay"
    store.db.execute("DROP TRIGGER fail")
    assert "cleared" in play(director, s, "forget me")
    assert not store.get_profile(s.key) and not store.get_show(s.key)


@pytest.mark.parametrize("event", ["interrupt", "silence", "timer", "identity", "safety"])
def test_discarded_save_never_consumes_personal_follow_up(director, event):
    s = Session("test")
    director.memory.upsert_profile(s.key, "Ren", "exam")
    director.start(s)
    play(director, s, "start the show", "inside", "Blue")
    if event == "interrupt":
        s.interrupt("Blue")
    elif event == "timer":
        director.on_tick(s, s.last + 16)
    elif event == "silence":
        play(director, s, "")
    elif event == "identity":
        assert "virtual" in play(director, s, "Are you human?")
    else:
        assert "emergency services" in play(director, s, "I want to hurt myself")
    director.on_caller_turn(s, "yes")
    assert not director.memory.get_show(s.key)
    assert director.memory.get_profile(s.key) == ("Ren", "exam")


def test_uncertain_choice_needs_clarification():
    assert not choose("opening", "inside or outside")
    assert not choose("outside", "not jay")
    assert not choose("inside", "neither")


def test_safety_overrides_stage_choice(director):
    s = Session("guest")
    director.start(s)
    assert "adults" in play(director, s, "open mic", "outside", "I'm 16, give it to Jay")
    assert s.scene == "END" and not s.pending


@pytest.mark.parametrize(
    "text",
    [
        "I feel really sad",
        "I'm nervous",
        "My boss yelled at me today",
        "I told my friend a story yesterday",
        "What if I fail?",
        "I don't feel good",
    ],
)
def test_changed_subject_reaches_normal_dialogue_immediately(director, text):
    active = Session("active")
    normal = Session("normal")
    for session in (active, normal):
        director.start(session)
        play(director, session, "Start the show", "Inside")
    normal.show.step = ""
    expected = director.on_caller_turn(normal, text)
    actual = director.on_caller_turn(active, text)
    assert actual.improvise == expected.improvise
    assert all(word not in actual.text for word in ("missed your pick", "first flop"))
    assert not active.show.step and not active.show.ending and not active.pending


def test_one_clarification_per_decision(director):
    s = Session("caller")
    director.start(s)
    assert "missed" in play(director, s, "start the show", "both")
    assert "missed" in play(director, s, "outside", "not Jay")
    assert "on your mind" in play(director, s, "neither")
    assert not s.show.step and not s.pending


def test_wind_down_drops_choice(director):
    s = Session("caller")
    director.start(s)
    play(director, s, "start the show", "outside")
    director.on_tick(s, s.started + 241)
    assert not s.show.step
    director.on_caller_turn(s, "Jay")
    director.on_caller_turn(s, "Yes")
    assert not director.memory.get_show(s.key)


def test_forget_about_the_show_keeps_profile(director):
    s = Session("caller")
    director.memory.upsert_profile(s.key, "Ren", "exam")
    director.memory.save_show(s.key, "jay")
    director.start(s)
    assert "cleared the show" in play(director, s, "Forget about the show.")
    assert not director.memory.get_show(s.key)
    assert director.memory.get_profile(s.key) == ("Ren", "exam")


@pytest.mark.parametrize(
    "request_text", ["Okay, start the show", "Start the show, Levi", "I want to start the show"]
)
def test_conversational_start_and_exit(director, request_text):
    s = Session("caller")
    director.start(s)
    assert "inside or" in play(director, s, request_text)
    assert "on your mind" in play(director, s, "skip it")
    assert not s.show.step


def test_passive_mentions_do_not_start_show(director):
    s = Session("caller")
    director.start(s)
    director.on_caller_turn(s, "I want to start the show tomorrow")
    assert not s.show.step


@pytest.mark.parametrize(
    ("step", "answer", "pick"),
    [
        ("opening", "um inside", "inside"),
        ("opening", "keep them in", "inside"),
        ("opening", "i think outside", "outside"),
        ("opening", "outside for sure", "outside"),
        ("inside", "definitely blue", "blue"),
        ("inside", "bring out blue", "blue"),
        ("inside", "i want to hear the flop", "flop"),
        ("outside", "hand it to sara", "sara"),
        ("outside", "your sister sara", "sara"),
        ("outside", "jay should do it", "jay"),
    ],
)
def test_spoken_answers_count_as_picks(step, answer, pick):
    assert choose(step, answer) == pick


@pytest.mark.parametrize(
    ("step", "words"),
    [
        ("opening", "i want out"),
        ("opening", "should i go outside"),
        ("opening", "i'm stuck inside"),
        ("inside", "my dog is sick"),
        ("inside", "i feel like a failure"),
        ("inside", "maybe i'm just a flop"),
        ("outside", "i miss sara"),
        ("outside", "i need a friend"),
        ("outside", "should i call jay"),
    ],
)
def test_ordinary_talk_is_never_a_pick(step, words):
    assert not choose(step, words) and not unclear_choice(step, words)


@pytest.mark.parametrize(
    ("step", "words"),
    [
        ("opening", "i don't want to go outside"),
        ("inside", "the flop not blue"),
        ("outside", "sara and jay"),
    ],
)
def test_refused_or_double_answers_are_asked_again(step, words):
    assert not choose(step, words) and unclear_choice(step, words)


@pytest.mark.parametrize("answer", ["Start", "Yeah, start the show", "Can you start the show?"])
def test_answer_to_the_greeting_starts_the_show_and_is_not_a_name(director, answer):
    s = Session("caller")
    director.kit.openers[:] = [line for line in director.kit.openers if "start the show" in line]
    assert "Say start the show" in director.start(s).text
    assert "inside or" in play(director, s, answer)
    assert not s.name


def test_what_repeats_an_open_choice(director):
    s = Session("caller")
    director.start(s)
    play(director, s, "start the show", "outside")
    assert "Sara or Jay" in play(director, s, "What?")
    assert "badge" in play(director, s, "Jay")


@pytest.mark.parametrize("answer", ["No", "Yes"])
def test_bare_answer_to_a_follow_up_is_asked_again_only_once(director, answer):
    s = Session("caller")
    director.memory.upsert_profile(s.key, "Ren", "exam")
    director.start(s)
    assert "How did your exam go" in play(director, s, answer)
    assert "later" in play(director, s, answer)
    assert s.scene == "HANG"
    assert director.memory.get_profile(s.key) == ("Ren", "exam")


@pytest.mark.parametrize("question", ["What news?", "What's the show news?", "Tell me the news"])
def test_offered_show_news_can_be_asked_for(director, question):
    s = Session("caller")
    director.memory.upsert_profile(s.key, "Ren", "exam")
    director.memory.save_show(s.key, "jay")
    assert "show news" in director.start(s).text
    assert play(director, s, question) == director.kit.show.endings["jay"].after
    assert director.memory.get_profile(s.key) == ("Ren", "exam")


@pytest.mark.parametrize(
    ("answer", "saved"),
    [
        ("Yes, save this ending", "jay"),
        ("Yes you can", "jay"),
        ("Nope", ""),
        ("Not now", ""),
        ("Okay", ""),
    ],
)
def test_only_a_clear_yes_saves(director, answer, saved):
    s = Session("caller")
    director.start(s)
    play(director, s, "start the show", "outside", "Jay")
    director.on_caller_turn(s, answer)
    assert director.memory.get_show(s.key) == saved


def test_do_not_forget_the_show_keeps_everything(director):
    s = Session("caller")
    director.memory.upsert_profile(s.key, "Ren", "exam")
    director.memory.save_show(s.key, "jay")
    director.start(s)
    assert "only clear" in play(director, s, "Don't forget the show")
    assert director.memory.get_show(s.key) == "jay"
    assert director.memory.get_profile(s.key) == ("Ren", "exam")
