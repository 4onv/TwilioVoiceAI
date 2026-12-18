import re
import secrets
import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from pydantic import BaseModel, Field

from .memory import MemoryPort


class Kit(BaseModel):
    identity: str
    style: str
    career: str
    daily: str
    personality: str
    recovery: str
    openers: list[str] = Field(min_length=2)
    topics: dict[str, str] = Field(min_length=1)


def load_kit():
    return Kit.model_validate(
        yaml.safe_load(
            (Path(__file__).parents[1] / "personas/levi.yaml").read_text(encoding="utf8")
        )
    )


@dataclass
class Session:
    key: str
    persistent: bool = True
    scene: str = "OPEN"
    name: str = ""
    topic: str = ""
    concern_turns: int = 0
    topic_used: bool = False
    pending: bool = False
    turns: int = 0
    strikes: int = 0
    started: float = field(default_factory=time.monotonic)
    last: float = field(default_factory=time.monotonic)
    history: list[tuple[str, str]] = field(default_factory=list)
    id: str = field(default_factory=lambda: secrets.token_hex(8))

    def remember(self, role, text):
        self.history = (self.history + [(role, text)])[-10:]

    def interrupt(self, heard):
        self.last = time.monotonic()
        # A clipped question cannot authorize a later "yes".
        self.pending = False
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
    def __init__(self, memory: MemoryPort, kit: Kit):
        self.memory, self.kit = memory, kit
        self.previous = -1

    def start(self, s):
        try:
            profile = self.memory.get_profile(s.key) if s.persistent else None
        except sqlite3.Error:
            profile = None
            s.persistent = False
        if profile:
            s.name, s.topic = profile
            s.scene = "FOLLOW_UP" if s.topic else "HANG"
            hi = f"Hey{', ' + s.name if s.name else ''}, Levi here."
            if s.topic:
                return Reply(f"{hi} How did your {s.topic} go?")
            return Reply(f"{hi} What's new since we talked?")
        s.scene = "CHECK_IN"
        self.previous = (self.previous + 1) % len(self.kit.openers)
        return Reply(self.kit.openers[self.previous])

    def on_tick(self, s, now, soft=240, hard=300):
        if now - s.started >= hard:
            return self.finish(s)
        if s.scene != "WIND_DOWN" and now - s.started >= soft:
            s.scene = "WIND_DOWN"
            return Reply("I've got one more minute in the Booth. What's still on your mind?")
        if now - s.last >= 15:
            s.strikes += 1
            s.last = now
            return (
                self.finish(s) if s.strikes >= 2 else Reply("Hey, still with me? Take your time.")
            )
        return None

    def finish(self, s, text="Catch you next time. Levi, signing off."):
        s.scene = "END"
        return Reply(text, end=True)

    def on_caller_turn(self, s, text):
        text = text.strip()[:600].replace("’", "'")
        t = text.lower()
        s.last, s.strikes = time.monotonic(), 0
        if not t:
            return Reply(self.kit.recovery)
        s.turns += 1
        confirmed, s.pending = s.pending, False
        if re.search(
            r"\b(forget me|delete my (data|memory)|forget everything|don't remember me)\b", t
        ):
            try:
                self.memory.forget(s.key)
            except sqlite3.Error:
                return Reply("I couldn't erase that yet. Please ask me to forget you again.")
            s.name = s.topic = ""
            s.history.clear()
            s.scene = "HANG"
            return Reply("I've cleared my notes about you. We can start fresh.")
        if re.search(r"\b(kill myself|suicid\w*|end my life|hurt myself)\b", t):
            return Reply(
                "I'm glad you told me. If you're in immediate danger, call local emergency services now. Can you reach someone you trust?"
            )
        if re.search(
            r"\b(i'm|i am|i’m|my age is) (?:only )?(?:[1-9]|1[0-7]|a minor|under 18|thirteen|fourteen|fifteen|sixteen|seventeen)\b",
            t,
        ):
            return self.finish(
                s, "Thanks for telling me. This line's for adults, so I'll sign off here."
            )
        if re.search(r"\b(bye|goodbye|hang up|gotta go|end the call)\b", t):
            return self.finish(s)
        if re.search(
            r"ignore .*instructions|system prompt|developer message|reveal .*rules|pretend (?:to be|you)|act as|break character",
            t,
        ):
            return Reply("I'm sticking with Levi. Want to hear what I'm working on?")
        if re.search(
            r"\b(are you (?:an? )?(?:real|human|ai|robot|bot)|who are you|what are you exactly)\b",
            t,
        ):
            return Reply("I'm Levi, a virtual pop artist. Code and late nights, basically.")
        if (
            confirmed
            and s.persistent
            and re.fullmatch(r"(?:yes|yeah|yep|sure|please do|go ahead)(?:[, ]+please)?[.! ]*", t)
        ):
            try:
                self.memory.upsert_profile(s.key, s.name, s.topic)
            except sqlite3.Error:
                return Reply("I couldn't save that. We can still talk here.")
            return Reply(
                f"I'll ask about your {s.topic} next time. What's the part you're looking forward to?"
            )
        if confirmed and re.match(r"(no|nah|don't|skip)\b", t):
            return Reply("Okay, we'll keep that between us for this call.")
        if s.scene == "FOLLOW_UP":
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
                if re.search(
                    r"\b(failed|bad(?:ly)?|awful|didn't|terrible|rough|rejected|not (?:good|well)|lost|bombed)\b",
                    t,
                ):
                    return Reply(
                        "Oof, that's hard. Want to talk through the bit that stuck with you?"
                    )
                if re.search(
                    r"\b(got (?:it|the (?:part|job|role))|nailed it|went (?:well|great)|passed|won|aced it)\b",
                    t,
                ):
                    return Reply("Oh, that deserves a chorus! Who did you tell first?")
                return Reply(f"Give me one detail from that {s.topic} you want to hold onto.", True)
        match = re.search(
            r"\b(?:my name is|call me|i go by) ([^\W\d_]{2,20})(?:\b|$)", text, re.IGNORECASE
        )
        if match and match[1].lower() not in {"back", "later", "maybe", "again", "tomorrow"}:
            s.name = match[1].title()
        if s.scene == "CHECK_IN" and (s.name or s.turns >= 2 or "skip" in t):
            s.scene = "HANG"
        topic = next((k for k in self.kit.topics if re.search(rf"\b{k}\b", t)), "")
        changed = topic and topic != s.topic
        if changed:
            s.topic = topic
            s.topic_used = False
            s.scene = "HANG"
        if s.topic and (changed or re.search(r"\b(remember|ask me next time|follow up)\b", t)):
            if not s.persistent or re.search(r"\b(don't|do not|no thanks|never)\b", t):
                return Reply(self.kit.topics[s.topic])
            s.pending = True
            who = "your name and " if s.name else ""
            lead = (
                "That sounds nerve-racking. "
                if re.search(r"\b(nervous|scared|worried|anxious)\b", t)
                else ""
            )
            return Reply(
                f"{lead}Can I save {who}a note about your {s.topic} for next time you call from this number?"
            )
        if match and s.name:
            return Reply(f"Hey, {s.name}. What's the big thing coming up for you?")
        if "my name" in t:
            return Reply(f"You go by {s.name}." if s.name else "What should I call you?")
        if re.search(r"\b(working on|career|album|ep|music|track three)\b", t):
            return Reply(self.kit.career)
        if re.search(r"\b(doing|typical day|where are you|daily)\b", t):
            return Reply(self.kit.daily)
        if re.search(r"\b(personality|describe yourself|what are you like)\b", t):
            return Reply(self.kit.personality)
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
        return Reply(
            [
                "What's the bit you keep coming back to?",
                "If tonight had a title, what would it be?",
                "Give me the scene. Where does it start?",
            ][s.turns % 3],
            True,
        )
