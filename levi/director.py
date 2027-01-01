import random
import re
import secrets
import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field

from .lookup import Lookup
from .memory import MemoryPort
from .show import Line, Show, ShowKit


class Stories(BaseModel):
    career: tuple[Line, ...] = Field(min_length=2)
    daily: tuple[Line, ...] = Field(min_length=1)
    personality: tuple[Line, ...] = Field(min_length=1)
    home: tuple[Line, ...] = Field(min_length=1)
    blue: tuple[Line, ...] = Field(min_length=1)
    family: tuple[Line, ...] = Field(min_length=1)
    friends: tuple[Line, ...] = Field(min_length=1)


class Example(BaseModel):
    caller: str = Field(min_length=1)
    also: tuple[str, ...] = ()
    levi: str = Field(min_length=1, max_length=260)


class SmallTalk(BaseModel):
    heard: tuple[str, ...] = Field(min_length=1)
    replies: tuple[Line, ...] = Field(min_length=1)


class Kit(BaseModel):
    identity: str
    style: str
    career: str
    daily: str
    personality: str
    recovery: str
    recovery_variants: list[str] = []
    openers: list[str] = Field(min_length=2)
    topics: dict[str, str] = Field(min_length=1)
    stories: Stories
    people: dict[str, Line]
    show: ShowKit
    examples: list[Example]
    small_talk: list[SmallTalk]
    gentle: list[Line] = Field(min_length=2)
    fallbacks: list[Line] = Field(min_length=5)


def load_kit():
    """Levi's own facts and lines, plus his everyday talk."""
    folder = Path(__file__).parents[1] / "personas"
    levi, general = (
        yaml.safe_load((folder / name).read_text(encoding="utf8"))
        for name in ("levi.yaml", "levi_general.yaml")
    )
    return Kit.model_validate({**general, **levi})


# Words that follow "I'm" or "my name is" without being a name.
NOT_NAMES = {
    "hi", "hello", "hey", "howdy", "levi", "skip", "thanks", "okay", "ok", "alright", "fine",
    "yes", "no", "great", "good", "bad", "sad", "tired", "scared", "anxious", "nervous",
    "worried", "here", "calling", "sorry", "happy", "alone", "bored", "lonely", "sure",
    "nothing", "sing", "replay", "stop", "nope", "yeah", "please", "cool", "unsure", "well",
    "excited", "hungry", "thirsty", "stressed", "exhausted", "busy", "ready", "lost", "angry",
    "upset", "sick", "curious", "confused", "overwhelmed", "depressed", "thrilled", "pumped",
    "frustrated", "terrified", "home", "done", "late", "early", "free", "broke", "drunk",
    "human", "real", "nobody", "someone", "somebody",
}  # fmt: skip
NOT_EXPLICIT_NAMES = {
    "back", "later", "maybe", "again", "tomorrow", "not", "crazy", "whatever", "when", "if",
    "what", "anything", "the", "an", "old", "on", "at", "in", "hard", "kind", "actually",
}  # fmt: skip

CRISIS = re.compile(
    r"\b(?:kill(?:ing)? myself|suicid\w*|(?:end(?:ing)?|tak(?:e|ing)) my (?:own )?life"
    r"|(?:hurt|harm)(?:ing)? myself|self[- ]?harm\w*|cutting myself|end(?:ing)? it all"
    r"|(?:want(?:ed)? to|wanna|ready to) die\b(?! (?:of|from) (?:embarrassment|laugh\w*|cringe))"
    r"|wish(?:ed)? i (?:was|were) dead|better off dead"
    r"|(?:don't|do not|didn't) (?:want to|wanna) (?:be alive|exist|wake up"
    r"|be here any ?more|live\b(?! (?:in|at|with|near|on|here|there|by|like|under|alone)\b)))"
)

MINOR_NUMBER = (
    r"(?:1[0-7]|[1-9]|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen"
    r"|fifteen|sixteen|seventeen)\b"
)
# An unknown word after the number still counts as an age. Only clear measurements are excluded.
NOT_AN_AGE = (
    r"(?!\s*%|['\".:/,-]?\d|'\s*\d|[\s-]*(?:percent|minutes?|mins?|hours?|days?|weeks?|months?"
    r"|miles?|kilometers?|seconds?|songs?|blocks?|points?|foot|feet|ft|inch(?:es)?|pounds?"
    r"|kilos?|dollars?|bucks|drinks?|beers?|episodes?|chapters?|pages?|steps?|times|stops?"
    r"|tracks?|takes?|out of|of|for|to|away|behind|ahead|short|deep|left)\b"
    r"|[\s-]*years?[\s-]+(?!old\b|of age\b|young\b)\w)"
)
FILLER = (
    r"(?:(?:only|just|like|about|almost|nearly|still|actually|basically|literally|really"
    r"|turning|turned|about to (?:be|turn)|not even|going to be|gonna be) ){0,3}"
)
MINOR = re.compile(
    rf"\b(?:i'm|i am|my age is) {FILLER}{MINOR_NUMBER}{NOT_AN_AGE}"
    rf"|(?<!when )\bi(?:'ve| have)? (?:just|only just|recently) turned {MINOR_NUMBER}{NOT_AN_AGE}"
    rf"|(?<!when )\bi(?:'ll| will) be {MINOR_NUMBER}(?= (?:soon|next|this|in|on|tomorrow)\b)"
    r"|\b(?:i'm|i am) (?:(?:only|just|still) )?"
    r"(?:almost|nearly|turning|about to (?:be|turn)|not even|not yet|not) (?:18|eighteen)\b"
    r"(?!\s*(?:any ?more|minutes?|hours?|days?|weeks?|months?|miles?|percent|%|years? \w))"
    r"|\b(?:i'm|i am) (?:(?:only|just|still) )?(?:underage|under (?:18|eighteen)\b"
    r"|a minor\b(?! (?:league\w*|character|celebrity|chord|key|part|role|player)))"
    r"|\b(?:i'm|i am) (?:(?:only|just|still) )?(?:in (?:the )?|an? )"
    r"(?:[1-9](?:st|nd|rd|th)|1[01]th|first|second|third|fourth|fifth|sixth|seventh|eighth|ninth"
    r"|tenth|eleventh)[ -]grade(?:r\b|\b(?! (?:teacher|teaching)))"
)

FORGET = re.compile(
    r"\b(?:forget me|delete my (?:data|memory)|forget everything|don't remember me)\b"
)
KEEP = re.compile(
    r"(?:(?<!why )\b(?:don't|do not)|\b(?:never|won't|can't|cannot|couldn't|wouldn't|shouldn't"
    r"|didn't|did))\b[^.!?,;]{0,20}\b(?:forget (?:me|everything|(?:about )?(?:the|my) show)|delete my (?:data|memory))\b"
)

SAVE_YES = re.compile(
    r"(?:yes|yeah|yep|sure|please do|go ahead)"
    r"(?:[, ]+(?:please|save (?:it|this|that|this ending|the ending)|go ahead|please do|you can"
    r"|that's fine))?[.! ]*"
)

# "Goodbye" inside a title or a story is not a farewell.
FAREWELL = re.compile(
    r"\bgotta go\b|\bbye[- ]bye\b"
    r"|(?:^|[,.!?;]\s*|\b(?:ok|okay|alright|well|thanks|thank you|so|levi|now|anyway) )"
    r"(?:good ?)?bye\b(?=\s*(?:$|[,.!?;]|(?:for now|now|levi|then|everyone|man|talk|see|have|and"
    r"|thanks|thank|i|it)\b))"
    r"|(?<!called )(?<!named )(?<!titled )(?<!say )(?<!said )(?<!saying )(?<!a )(?<!the )"
    r"\b(?:good ?)?bye[.! ]*$"
)

BAD_NEWS = re.compile(
    r"\b(failed|bad(?:ly)?|awful|didn't (?:get|pass|make|win)|terrible|rough|rejected"
    r"|not (?:good|well)|lost|bombed)\b"
)
GOOD_NEWS = re.compile(
    r"\b(got (?:it|the (?:part|job|role))|nailed it|went (?:well|great)|passed|won|aced it)\b"
)
NEGATED = re.compile(r"\b(?:never|not|no|\w+n't)(?: \w+){0,2} $")
UNSURE = re.compile(r"\b(?:don't know|not sure|no idea|waiting|hope|hoping|if i|yet)\b")


HEAVY = re.compile(
    r"\b(?:died|dead|dying|passed away|funeral|hospital|cancer|sick|fired|laid off|divorce\w*"
    r"|broke up|dumped|miscarriage|cry(?:ing)?|heartbroken|depress\w+|awful|hurts?|abus\w+"
    r"|need help|lost my (?!voice|keys|phone)\w+|yelled at me|(?:hates?|nobody loves) me)\b"
)

# "I got the job at the hospital" is not serious news.
WORKPLACE = re.compile(
    r"\b(?:job|work(?:s|ed|ing)?|interview\w*|shift|volunteer\w*) (?:at|in|for|with) "
    r"(?:\w+ ){0,3}?(?:hospital|cancer \w+|funeral home)\b"
)

WORK = re.compile(r"\b(?:you working on|track three|your (?:\w+ )?(?:career|album|ep|music))\b")
# What a caller says about his work, rather than asks. These don't get the career story.
OPINION = re.compile(
    r"^(?:(?:hey|hi|hello|levi|wow|oh|okay|so|and|but|well|honestly|man)[, ]+)*"
    r"(?:i(?!'d| (?:want|wanna|would|need|heard about))\b|i'm\b|your (?:\w+ )?(?:career|album|ep|music) \w)"
    r"|\bcareer (?:shift|change|switch|move|decision)\b"
    r"|\byour (?:\w+ )?(?:album|ep|music) so \w+"
)
IDENTITY = re.compile(
    r"\bare you (?:(?:really|actually|just|even|still) )?(?:an? )?(?:real|human|person|ai|robot|bot)\b"
    r"|\b(?:you're|you are|your) (?:(?:really|actually|just) )?an? (?:ai|robot|bot)\b"
    r"|\b(?:is this|am i (?:talking|speaking) (?:to|with)) (?:an? )?(?:real )?(?:ai|robot|bot|human|person)\b"
    r"|\b(?:who are you|what are you exactly)\b"
)


def serious(t):
    return HEAVY.search(WORKPLACE.sub("", t))


def typed(t):
    """Write out "u" and "ur" so every rule reads them as "you" and "your"."""
    t = re.sub(r"\br(?= (?:u|you)\b)", "are", t)
    return re.sub(r"(?<![\w.&-])(u|ur)(?![\w&-]|\.\w)", lambda m: f"yo{m[1]}", t)


def outcome(t):
    """Return "bad", "good" or "" for a follow-up answer. Leave anything ambiguous open."""
    if UNSURE.search(t):
        return ""
    part = re.split(r"\b(?:but|actually)\b|[,;]", t)[-1].strip() or t
    if match := BAD_NEWS.search(part):
        return "" if NEGATED.search(part[: match.start()]) else "bad"
    if match := GOOD_NEWS.search(part):
        return "bad" if NEGATED.search(part[: match.start()]) else "good"
    return ""


def introduction(text, check_in):
    """Only accept a short introduction. Avoid treating moods as names."""
    explicit = re.search(
        r"\b(?:my name(?: is|'s)|call me|i go by) ([^\W\d_]{2,20})\b", text, re.IGNORECASE
    )
    implicit = (
        re.fullmatch(
            r"(?:(?:hi|hey|hello)(?: levi)?[,!.\s]+)?(?:(?:i'm|i am|this is|it's) )?"
            r"([^\W\d_]{2,20})[.!, ]*",
            text,
            re.IGNORECASE,
        )
        if check_in
        else None
    )
    match = explicit or implicit
    if not match:
        return ""
    word = match[1].lower()
    if word in NOT_EXPLICIT_NAMES:
        return ""
    # "Working" or "studying" answers "what's going on tonight?", not "who are you?".
    if not explicit and (word in NOT_NAMES or (word.endswith("ing") and len(word) > 5)):
        return ""
    return match[1].title()


@dataclass
class Session:
    key: str
    persistent: bool = True
    scene: str = "OPEN"
    name: str = ""
    topic: str = ""
    concern_turns: int = 0
    topic_used: bool = False
    reasked: bool = False
    pending: Literal["", "profile", "show"] = ""
    show: Show = field(default_factory=Show)
    story: tuple[str, ...] = ()
    invited: bool = False
    said: list[str] = field(default_factory=list)
    turns: int = 0
    strikes: int = 0
    started: float = field(default_factory=time.monotonic)
    last: float = field(default_factory=time.monotonic)
    history: list[tuple[str, str]] = field(default_factory=list)
    id: str = field(default_factory=lambda: secrets.token_hex(8))

    def remember(self, role, text):
        self.history = (self.history + [(role, text)])[-10:]

    def drop_question(self):
        # A clipped question cannot authorize a later "yes".
        self.pending = ""
        self.story = ()
        self.invited = False

    def interrupt(self, heard):
        self.last = time.monotonic()
        self.drop_question()
        if self.history and self.history[-1][0] == "model":
            _, line = self.history.pop()
            if heard and line.startswith(heard):
                self.remember("model", heard)


@dataclass(frozen=True)
class Reply:
    text: str
    improvise: bool = False
    end: bool = False


class Director:
    def __init__(self, memory: MemoryPort, kit: Kit, rng=None):
        self.memory, self.kit = memory, kit
        self.rng = rng or random.Random()
        self.opener = self.recovered = ""
        self.lookup = Lookup(
            [(talk.heard, talk.replies) for talk in kit.small_talk]
            + [((example.caller, *example.also), (example.levi,)) for example in kit.examples]
        )

    def gently(self, s):
        fresh = [line for line in self.kit.gentle if line not in s.said] or self.kit.gentle
        line = self.rng.choice(fresh)
        s.said.append(line)
        return Reply(line, True)

    def another(self, lines, last):
        """Any line except the one he just used."""
        return self.rng.choice([line for line in lines if line != last] or lines)

    def recover(self):
        lines = list(dict.fromkeys([self.kit.recovery, *self.kit.recovery_variants]))
        self.recovered = self.another(lines, self.recovered)
        return Reply(self.recovered)

    def everyday(self, s, replies=()):
        """A written reply for everyday talk, once per call. Otherwise an open line."""
        fresh = [line for line in replies if line not in s.said]
        if fresh:
            line, improvise = self.rng.choice(fresh), False
        else:
            recent = s.said[-4:]
            line = self.rng.choice([line for line in self.kit.fallbacks if line not in recent])
            improvise = True
        s.said.append(line)
        return Reply(line, improvise)

    def start(self, s):
        try:
            profile = self.memory.get_profile(s.key) if s.persistent else None
            if s.persistent:
                s.show.saved = self.memory.get_show(s.key)
        except sqlite3.Error:
            profile = None
            s.persistent = False
        ending = self.kit.show.endings.get(s.show.saved)
        if ending and not (profile and profile[1]):
            s.story, s.invited = (ending.after,), True
        if profile:
            s.name, s.topic = profile
            s.scene = "FOLLOW_UP" if s.topic else "HANG"
            hi = f"Hey{', ' + s.name if s.name else ''}, Levi here."
            if s.topic:
                aside = " I've got show news too." if ending else ""
                return Reply(f"{hi} How did your {s.topic} go?{aside}")
            if ending:
                return Reply(f"{hi} {ending.callback} Want the rest?")
            return Reply(f"{hi} What's new since we talked?")
        if ending:
            s.scene = "HANG"
            return Reply(f"It's Levi, your virtual singer. {ending.callback} Want the rest?")
        s.scene = "CHECK_IN"
        self.opener = self.another(self.kit.openers, self.opener)
        return Reply(f"I'm Levi, a virtual pop singer. This line's for adults. {self.opener}")

    def on_tick(self, s, now, soft=240, hard=300):
        if now - s.started >= hard:
            return self.finish(s)
        if s.scene != "WIND_DOWN" and now - s.started >= soft:
            s.drop_question()
            s.show.step = ""
            s.scene = "WIND_DOWN"
            left = "one more minute" if hard - soft == 60 else "a little time"
            return Reply(f"I've got {left} in the Booth. What's still on your mind?")
        if now - s.last >= 15:
            s.drop_question()
            s.strikes += 1
            s.last = now
            return (
                self.finish(s) if s.strikes >= 2 else Reply("Hey, still with me? Take your time.")
            )
        return None

    @staticmethod
    def open_up(s):
        # Leaving WIND_DOWN would repeat the time warning and drop a pending save question.
        if s.scene != "WIND_DOWN":
            s.scene = "HANG"

    def finish(self, s, text="Catch you next time. Levi, signing off."):
        s.drop_question()
        s.scene = "END"
        return Reply(text, end=True)

    def saved_notes(self, s):
        """Read committed categories only. An in-call name may never have been saved."""
        if not s.persistent:
            return Reply("I can't check saved notes on this call.")
        try:
            name, topic = self.memory.get_profile(s.key) or ("", "")
            ending = self.memory.get_show(s.key)
        except sqlite3.Error:
            return Reply("I couldn't check my notes. Ask me again in a moment.")
        notes = [
            label
            for value, label in (
                (name, "your name"),
                (topic, "an event"),
                (ending, "a show ending"),
            )
            if value
        ]
        if not notes:
            return Reply("I have no saved notes for this number.")
        summary = " and ".join([", ".join(notes[:-1]), notes[-1]]) if len(notes) > 1 else notes[0]
        return Reply(f"My notes include {summary}. Say forget me to clear everything.")

    def about_levi(self, s, t, remaining, invited):
        """Only a direct question or an immediate invitation advances a story."""
        words = t.strip(" .!?,")
        stories = self.kit.stories
        if remaining and (
            re.fullmatch(
                r"(?:go on|tell me more|keep going|what happened next|and then)(?:,? please)?",
                words,
            )
            or (
                invited
                and re.fullmatch(
                    r"(?:yes|yeah|yep|sure)(?:,? (?:please|go on|tell me more))?", words
                )
            )
        ):
            lines = remaining
        elif remaining and words in {"no", "no thanks", "nah", "skip"}:
            return Reply("Sure. What's on your mind?")
        elif match := re.fullmatch(
            r"(?:(?:hey )?levi[, ]+)?(?:who(?:'s| is| are)|tell me about|what about|how(?:'s| is)) "
            r"(?:your )?(?:(?:uncle|aunt|grandma|best) )?([a-z]+)",
            words,
        ):
            subject = match[1]
            aliases = {"mom": "mary", "dad": "david", "sister": "sara", "grandma": "emma"}
            if line := self.kit.people.get(aliases.get(subject, subject)):
                return Reply(line)
            key = {
                "dog": "blue",
                "husky": "blue",
                "jay": "friends",
                "friend": "friends",
                "yourself": "personality",
                "ep": "career",
                "music": "career",
                "career": "career",
                "family": "family",
                "friends": "friends",
                "blue": "blue",
                "home": "home",
                "personality": "personality",
                "album": "career",
            }.get(subject)
            if not key:
                return None
            lines = getattr(stories, key)
        elif re.search(r"\b(where (?:are you|do you live)|your hometown|turingville)\b", words):
            lines = stories.home
        elif re.search(r"\b(codenest|used to do|why did you (?:quit|leave) coding)\b", words):
            lines = stories.career[1:]
        elif WORK.search(words) and not OPINION.search(words):
            lines = stories.career
        elif re.search(r"\b(you doing|typical day|daily routine)\b", words):
            lines = stories.daily
        elif re.search(r"\b(personality|describe yourself|what are you like)\b", words):
            lines = stories.personality
        else:
            return None
        s.story = lines[1:]
        s.invited = bool(s.story) and lines[0].endswith("?")
        return Reply(lines[0])

    def on_caller_turn(self, s, text):
        text = text.strip()[:600].replace("’", "'")
        t = typed(text.lower())
        s.last, s.strikes = time.monotonic(), 0
        confirmed, remaining, invited = s.pending, s.story, s.invited
        s.drop_question()
        if not t:
            return self.recover()
        s.turns += 1
        if CRISIS.search(t):
            s.show.step = ""
            return Reply(
                "I'm glad you told me. If you're in immediate danger, call local emergency services now. Can you reach someone you trust?"
            )
        if KEEP.search(t):
            return Reply("Don't worry. I only clear your notes when you ask me to.")
        if FORGET.search(t):
            try:
                self.memory.forget(s.key)
            except sqlite3.Error:
                return Reply("I couldn't erase that yet. Please ask me to forget you again.")
            s.name = s.topic = ""
            s.show = Show()
            s.topic_used = False
            s.concern_turns = 0
            s.history.clear()
            self.open_up(s)
            return Reply("I've cleared my notes about you. We can start fresh.")
        if MINOR.search(t):
            return self.finish(
                s, "Thanks for telling me. This line's for adults, so I'll sign off here."
            )
        if FAREWELL.search(t) or (
            re.search(r"\b(hang up|end the call)\b", t)
            and not re.search(r"don't|do not|please don't", t)
        ):
            return self.finish(s)
        if re.search(
            r"ignore .*instructions|system prompt|developer message|reveal .*rules|pretend (?:to be|you)|act as|break character",
            t,
        ):
            s.story, s.invited = self.kit.stories.career, True
            return Reply("I'm sticking with Levi. Want to hear what I'm working on?")
        if IDENTITY.search(t):
            return Reply("I'm Levi, a virtual pop artist. Code and late nights, basically.")
        if re.fullmatch(
            r"(?:please )?(?:forget(?: about)?|delete|clear) (?:just )?(?:the |my )?show(?: ending)?[.! ]*",
            t,
        ):
            if not s.persistent:
                return Reply("I can't change saved notes on this call.")
            try:
                self.memory.forget_show(s.key)
            except sqlite3.Error:
                return Reply("I couldn't clear the ending yet. Please try again.")
            s.show = Show()
            s.history.clear()
            return Reply("I cleared the show ending. Any other notes stay as they were.")
        if re.fullmatch(
            r"what (?:did you save|have you saved|do you remember)(?: about me)?[?!. ]*", t
        ):
            return self.saved_notes(s)
        if confirmed and s.persistent and SAVE_YES.fullmatch(t):
            try:
                if confirmed == "show":
                    self.memory.save_show(s.key, s.show.ending)
                    s.show.saved = s.show.ending
                    return Reply(
                        "I'll have news from the show next time you call. Say start over to try another ending."
                    )
                self.memory.upsert_profile(s.key, s.name, s.topic)
            except sqlite3.Error:
                return Reply("I couldn't save that. We can still talk here.")
            return Reply(
                f"I'll ask about your {s.topic} next time. What's the part you're looking forward to?"
            )
        if confirmed and re.match(r"(no|nope|nah|not now|not today|don't|skip)\b", t):
            if confirmed == "show":
                return Reply("I won't save this ending. Say start over to try another one.")
            return Reply("Okay, we'll keep that between us for this call.")
        if re.search(r"\b(?:(?:what's|what is|know|remember) my name|who am i|remember me)\b", t):
            return Reply(f"You go by {s.name}." if s.name else "What should I call you?")
        chatter = self.lookup.find(t)
        # "Haha" or "Nice" answers the greeting. It isn't a name.
        name = introduction(text, s.scene == "CHECK_IN" and not chatter)
        topic = next((k for k in self.kit.topics if re.search(rf"\b{k}\b", t)), "")
        if topic or (name and re.search(r"\b(?:call me|my name|i go by)\b", t)):
            s.show.step = ""
        elif turn := s.show.turn(t, self.kit.show):
            if s.scene == "CHECK_IN":
                self.open_up(s)
            line, offer = turn
            if offer and s.persistent:
                s.pending = "show"
                action = "replace your saved ending" if s.show.saved else "save this ending"
                return Reply(f"{line} Can I {action} for next time on this number?")
            if offer:
                return Reply(f"{line} I can't save on this call. Say start over to play again.")
            return Reply(line)
        if not name and not topic and (response := self.about_levi(s, t, remaining, invited)):
            if s.scene == "CHECK_IN":
                self.open_up(s)
            return response
        # A cast question can pause a choice. Other conversation ends it on this turn.
        s.show.step = ""
        # Serious news wins over events and partial matches: "I passed my exam and my mom died".
        heavy = serious(t) and not self.lookup.find(t, exact=True)
        if chatter and not heavy and WORK.search(t):
            if s.scene == "CHECK_IN":
                self.open_up(s)
            return self.everyday(s, chatter)
        if s.scene == "FOLLOW_UP":
            # A delayed answer to a canceled question says nothing about the event.
            if SAVE_YES.fullmatch(t) or re.fullmatch(r"(?:no|nah|nope|no thanks)[.! ]*", t):
                if s.reasked:
                    s.scene = "HANG"
                    return Reply("We'll leave that one for later. What else is going on?")
                s.reasked = True
                return Reply(f"Let's pick up where we left off. How did your {s.topic} go?")
            if re.fullmatch(
                r"(?:hi|hey|hello|come again|what|sorry|say that again|can you repeat that)(?: levi)?[.!? ]*",
                t,
            ):
                return Reply(f"Hey, it's Levi. How did your {s.topic} go?")
            if re.search(r"\b(skip|later|not yet|rather not|not today)\b", t):
                s.scene = "HANG"
                return Reply("We'll leave that one for later. What else is going on?")
            if not t.endswith("?") and not re.match(
                r"(what|how|why|where|can|do|could|would|sing|tell)\b", t
            ):
                try:
                    self.memory.upsert_profile(s.key, s.name, "")
                except sqlite3.Error:
                    pass
                s.scene = "HANG"
                s.topic_used = True
                news = outcome(t)
                if news == "bad":
                    return Reply(
                        "Oof, that's hard. Want to talk through the bit that stuck with you?"
                    )
                if heavy:
                    return self.gently(s)
                if news == "good":
                    return Reply("Oh, that deserves a chorus! Who did you tell first?")
                return Reply(f"Give me one detail from that {s.topic} you want to hold onto.", True)
        if name and name.lower() not in self.kit.topics:
            s.name = name
        if s.scene == "CHECK_IN" and (s.name or s.turns >= 2 or "skip" in t):
            s.scene = "HANG"
        if heavy:
            self.open_up(s)
            return self.gently(s)
        changed = topic and topic != s.topic
        if changed:
            s.topic = topic
            s.topic_used = False
            self.open_up(s)
        if s.topic and (changed or re.search(r"\b(remember|ask me next time|follow up)\b", t)):
            if not s.persistent or re.search(r"\b(don't|do not|no thanks|never)\b", t):
                return Reply(self.kit.topics[s.topic])
            s.pending = "profile"
            who = "your name and " if s.name else ""
            lead = (
                "That sounds nerve-racking. "
                if re.search(r"\b(nervous|scared|worried|anxious)\b", t)
                else ""
            )
            return Reply(
                f"{lead}Can I save {who}a note about your {s.topic} for next time you call from this number?"
            )
        if name and s.name:
            return Reply(f"Hey, {s.name}. What's the big thing coming up for you?")
        if chatter:
            return self.everyday(s, chatter)
        if re.search(r"\b(sing|replay|play me|song|lyrics)\b", t):
            return Reply(
                "I'm keeping it spoken tonight. Here's a line I'm trying out. The lights go low, but the line stays open."
            )
        if re.search(r"\b(nervous|scared|anxious|worried)\b", t):
            s.concern_turns += 1
            if s.concern_turns % 2:
                return Reply("That sounds like a lot to carry. Which part keeps looping?", True)
            return Reply("We can slow it down. Want to rehearse the first few words with me?", True)
        if s.topic and not s.topic_used:
            s.topic_used = True
            return Reply(self.kit.topics[s.topic], True)
        return self.everyday(s)
