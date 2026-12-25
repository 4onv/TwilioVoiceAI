"""A two-choice open mic. Only the director may commit an ending to memory."""

import re
from dataclasses import dataclass
from typing import Annotated

from pydantic import BaseModel, Field, model_validator

Line = Annotated[str, Field(min_length=1, max_length=140)]


class Ending(BaseModel):
    result: Line
    callback: Line
    after: Line


OPTIONS = {
    "opening": {
        "inside": "inside|indoors|room|^stay$|stay in",
        "outside": "outside|outdoors|street",
    },
    "inside": {"flop": "flop|failure|story|first time", "blue": "blue|dog|husky"},
    "outside": {"sara": "sara|sarah|sister", "jay": "jay|j|friend"},
}


class ShowKit(BaseModel):
    opening: Line
    inside: Line
    outside: Line
    endings: dict[str, Ending]

    @model_validator(mode="after")
    def check_endings(self):
        if self.endings.keys() != OPTIONS["inside"].keys() | OPTIONS["outside"].keys():
            raise ValueError("Each stage choice needs a result and a callback")
        return self


def choose(step, words):
    """Never guess when the caller names both options or rejects a choice."""
    if re.search(r"\b(?:not|never|no|neither|don't|dont|both|can't|without)\b", words):
        return ""
    choices = OPTIONS[step]
    matches = [k for k, pattern in choices.items() if re.search(rf"\b(?:{pattern})\b", words)]
    if len(matches) == 1:
        return matches[0]
    if words in ("first", "the first one", "option one", "one"):
        return next(iter(choices))
    if words in ("second", "the second one", "option two", "two"):
        return list(choices)[1]
    return ""


START = re.compile(
    r"(?:(?:please|let's|can we|let us) )?(?:(?:start|play|do|restart) (?:the |a )?)?"
    r"(?:open mic(?: night)?|show|backstage|backstage story)(?: please)?"
)
HELP = {"help", "what can i do", "what can we do", "what can i say", "what are my options"}
REPEAT = {"repeat", "repeat that", "say that again", "what were the choices", "come again"}


@dataclass
class Show:
    step: str = ""
    ending: str = ""
    saved: str = ""

    def turn(self, text: str, kit: ShowKit) -> tuple[str, bool] | None:
        """Return spoken text and whether to offer a save, or yield to ordinary talk."""
        words = re.sub(r"[.!?,]+", " ", text).strip()
        words = " ".join(words.split())
        if START.fullmatch(words) or (
            words == "start over" and (self.step or self.ending or self.saved)
        ):
            self.step, self.ending = "opening", ""
            return kit.opening, False
        if words in {"what happened next", "how did the show go", "what happened after the show"}:
            ending = kit.endings.get(self.ending or self.saved)
            if ending:
                return ending.after, False
        if words in {"recap", "recap the show", "what did we choose"}:
            ending = kit.endings.get(self.ending or self.saved)
            if ending:
                return ending.result, False
        if words in {"save the show", "remember the show"} and self.ending:
            return kit.endings[self.ending].result, True
        if words in {"go back", "undo", "change my mind"} and (self.step or self.ending):
            if self.ending:
                self.step = "inside" if self.ending in OPTIONS["inside"] else "outside"
                self.ending = ""
            else:
                self.step = "opening"
            return getattr(kit, self.step), False
        if self.step:
            if words in HELP | REPEAT:
                return getattr(kit, self.step), False
            if words in {"skip", "stop", "stop the show", "just talk", "never mind", "cancel"}:
                self.step = ""
                return "Back to you. What's on your mind?", False
            # Let direct questions about the cast go to the regular character dialogue.
            if re.match(
                r"(?:who|how|where|what|tell me about|why)\b", words
            ) and not words.startswith("what about "):
                return None
            pick = choose(self.step, words)
            if not pick:
                return "I missed your pick. " + getattr(kit, self.step), False
            if self.step == "opening":
                self.step = pick
                return getattr(kit, pick), False
            self.step, self.ending = "", pick
            return kit.endings[pick].result, True
        if words in HELP:
            return (
                "Say start the show to help me out backstage, ask about Blue, or tell me what's coming up for you.",
                False,
            )
        return None
