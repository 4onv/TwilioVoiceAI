"""Find the reply for everyday talk, even when the wording is a little different."""

import re
from difflib import SequenceMatcher

SPOKEN = {
    "whats": "what is", "hows": "how is", "whos": "who is", "dont": "do not", "im": "i am",
    "cant": "can not", "won't": "will not", "can't": "can not", "gonna": "going to",
    "wanna": "want to", "u": "you", "ur": "your", "ya": "you", "thx": "thanks", "sup": "what is up",
    "favourite": "favorite", "fave": "favorite", "yo": "hi", "hey": "hi", "hello": "hi",
    "howdy": "hi", "hiya": "hi", "alrighty": "alright", "ok": "okay",
}  # fmt: skip
ENDINGS = {"n't": " not", "'m": " am", "'re": " are", "'s": " is", "'ve": " have", "'ll": " will"}
FILLER = {
    "hi", "um", "uh", "er", "hmm", "oh", "ah", "well", "okay", "so", "levi", "just", "really",
    "actually", "very", "please", "there", "man", "dude", "bro", "friend", "buddy", "today",
    "tonight", "now", "right", "then", "anyway", "like", "kinda", "pretty",
}  # fmt: skip
SMALL = {
    "a", "an", "the", "is", "are", "am", "was", "were", "be", "been", "do", "does", "did", "to",
    "of", "in", "on", "at", "for", "from", "it", "its", "that", "this", "these", "those",
    "with", "and", "but", "or", "about", "than", "some", "any", "going", "gonna", "will",
    "would", "can", "could", "we", "us", "our", "i", "me", "my", "mine", "you", "your", "yours",
    "not", "no", "never", "without",
}  # fmt: skip
# "I almost passed" and "I wish I passed" are not "I passed".
UNSURE = {
    "almost", "nearly", "wish", "wishing", "wished", "hope", "hoping", "hoped", "thought",
    "maybe", "perhaps", "might", "probably",
}  # fmt: skip
ASKING = {"what", "how", "why", "who", "when", "where", "which"}
CLOSE = 0.85
MATCH = 0.75


class Phrase:
    """One sentence as the words that carry its meaning."""

    def __init__(self, text):
        text = text.lower().replace("’", "'")
        text = " ".join(SPOKEN.get(w, w) for w in re.findall(r"[a-z']+", text))
        for ending, full in ENDINGS.items():
            text = re.sub(rf"{ending}\b", full, text)
        said = re.findall(r"[a-z]+", text)
        # "Okay" alone is an answer. "Okay, how are you?" is a question with a filler word.
        self.words = [w for w in said if w not in FILLER] or list(
            dict.fromkeys(w for w in said if w not in {"levi", "there"})
        )
        words = set(self.words)
        self.me = bool(words & {"i", "me", "my", "mine"})
        self.you = bool(words & {"you", "your", "yours"})
        self.refuses = bool(words & {"not", "no", "never", "without"})
        self.unsure = bool(words & UNSURE)
        self.meaning = {w: 0.5 if w in ASKING else 1 for w in words - SMALL}


def same(a, b):
    """Allow a small mishearing in a longer word. Short words must be exact."""
    if a.rstrip("s") == b.rstrip("s"):
        return True
    return (
        min(len(a), len(b)) >= 5 and a[0] == b[0] and SequenceMatcher(None, a, b).ratio() >= CLOSE
    )


def score(heard, known):
    """How well a caller's words match a known phrase, from 0 to 1."""
    if heard.words == known.words:
        return 1.0
    # "I'm gay" is not "Are you gay?", and "I didn't get it" is not "I got it".
    if (heard.me, heard.you, heard.refuses) != (known.me, known.you, known.refuses):
        return 0.0
    if heard.unsure and not known.unsure:
        return 0.0
    total = sum(known.meaning.values())
    if total < 1:
        return 0.0
    found = sum(
        weight
        for word, weight in known.meaning.items()
        if any(same(word, other) for other in heard.meaning)
    )
    # One missing word changes a short phrase: "failed my driving test", "my driving test".
    if found < total and (len(known.meaning) < 4 or found <= MATCH * total):
        return 0.0
    return 2 * found / (total + max(found, sum(heard.meaning.values())))


class Lookup:
    def __init__(self, entries):
        """Entries are pairs of (phrases, replies)."""
        self.known = [(Phrase(text), replies) for phrases, replies in entries for text in phrases]

    def find(self, text, exact=False):
        """Return the replies for the closest phrase, or nothing."""
        heard = Phrase(text)
        best, replies = max(
            ((score(heard, known), replies) for known, replies in self.known),
            key=lambda pair: pair[0],
            default=(0, ()),
        )
        return replies if best >= (1 if exact else MATCH) else ()
