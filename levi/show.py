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
        "inside": "inside|indoors|room|stay|stay in",
        "outside": "outside|outdoors|street",
    },
    "inside": {"flop": "(?:first )?flop|failure|story|first time", "blue": "blue|dog|husky"},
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
    choices = OPTIONS[step]
    # Match a complete answer, not a noun inside an unrelated sentence.
    answer = re.sub(
        r"^(?:(?:let's|i choose|i pick|please) )?"
        r"(?:(?:keep them|take (?:it|the show)|go|stay|introduce|tell(?: them about)?|"
        r"give (?:it|the camera) to|give|what about) )?(?:(?:the|your) )?",
        "",
        words,
    )
    answer = re.sub(r"(?: the camera)?(?: please)?$", "", answer)
    matches = [k for k, pattern in choices.items() if re.fullmatch(pattern, answer)]
    if len(matches) == 1:
        return matches[0]
    if answer in ("first", "first one", "option one", "one"):
        return next(iter(choices))
    if answer in ("second", "second one", "option two", "two"):
        return list(choices)[1]
    return ""


def unclear_choice(step, words):
    """Clarify only an ambiguous answer to the current question."""
    if words in {
        "yes",
        "yeah",
        "sure",
        "no",
        "both",
        "either",
        "neither",
        "i don't know",
        "not sure",
    }:
        return True
    options = "|".join(OPTIONS[step].values())
    return (
        re.fullmatch(rf"(?:not |no )?(?:{options})(?: (?:or|and) (?:{options}))?", words)
        is not None
    )


START = re.compile(
    r"(?:okay )?(?:(?:please|let's|can we|let us|i want to) )?(?:(?:start|play|do|restart) (?:the |a )?)?"
    r"(?:open mic(?: night)?|show|backstage|backstage story)(?: please)?(?: levi)?"
)
HELP = {"help", "what can i do", "what can we do", "what can i say", "what are my options"}
REPEAT = {"repeat", "repeat that", "say that again", "what were the choices", "come again"}


@dataclass
class Show:
    step: str = ""
    ending: str = ""
    saved: str = ""
    clarified: bool = False

    def turn(self, text: str, kit: ShowKit) -> tuple[str, bool] | None:
        """Return spoken text and whether to offer a save, or yield to ordinary talk."""
        words = re.sub(r"[.!?,]+", " ", text).strip()
        words = " ".join(words.split())
        if START.fullmatch(words) or (
            words == "start over" and (self.step or self.ending or self.saved)
        ):
            self.step, self.ending = "opening", ""
            self.clarified = False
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
            self.clarified = False
            if self.ending:
                self.step = "inside" if self.ending in OPTIONS["inside"] else "outside"
                self.ending = ""
            else:
                self.step = "opening"
            return getattr(kit, self.step), False
        if self.step:
            if words in HELP | REPEAT:
                return getattr(kit, self.step), False
            if words in {
                "skip",
                "skip it",
                "stop",
                "stop the show",
                "just talk",
                "never mind",
                "cancel",
            }:
                self.step = ""
                return "Back to you. What's on your mind?", False
            pick = choose(self.step, words)
            if not pick:
                if not unclear_choice(self.step, words):
                    return None
                if self.clarified:
                    self.step = ""
                    return "Back to you. What's on your mind?", False
                self.clarified = True
                return "I missed your pick. " + getattr(kit, self.step), False
            self.clarified = False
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
