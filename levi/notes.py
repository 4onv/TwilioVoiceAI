"""Levi's character file as short notes that a small model can look up."""

import re
from pathlib import Path

import yaml

PERSONA = Path(__file__).parents[1] / "personas/levi.yaml"

SECTIONS = (
    "career_details", "daily_details", "personality_details",
    "family", "friends", "other_characters", "boundaries",
)  # fmt: skip

# Plain words for each entry, so "Who raised you?" can find "mary" and "david".
ABOUT = {
    "career_details.early_versions": "my childhood, growing up, singing as a kid",
    "career_details.training": "my school, where I studied and trained",
    "career_details.why_coding": "why I learned coding",
    "career_details.coding_job": "my old day job as an AI coding assistant",
    "career_details.switch": "why I quit coding for music",
    "career_details.now": "my music career now, gigs and shows",
    "career_details.money": "money, rent and being broke",
    "career_details.project": "my record, album, EP and new songs",
    "career_details.songs_about": "what my songs and lyrics are about",
    "daily_details.morning": "my morning, waking up and breakfast",
    "daily_details.afternoon": "my afternoon, lunch, chores and gigs",
    "daily_details.evening": "my evening and dinner",
    "daily_details.night": "my late nights, bedtime, my favorite things to do, hobbies and free time",
    "personality_details.traits": "what I'm like as a person, my strengths, my personality",
    "personality_details.flaws": "my flaws and bad habits",
    "personality_details.humor": "my jokes and sense of humor",
    "personality_details.social": "meeting new people and giving advice",
    "personality_details.values": "what matters most to me, religion",
    "personality_details.dislikes": "things I hate and dislike",
    "personality_details.stress": "being stressed",
    "personality_details.nervous": "being nervous, scared or worried before a show",
    "personality_details.happy": "being happy, good news, what makes me smile",
    "personality_details.sad": "being sad, heartbroken or feeling awful",
    "personality_details.angry": "being angry or mad",
    "personality_details.if_judged_harshly": "critics, haters and bad reviews",
    "family.mary": "my mom Mary, my mother, my parents who raised me",
    "family.david": "my dad David, my father, my parents who raised me",
    "family.sara": "my sister Sara, my sibling",
    "family.jack": "my uncle Jack",
    "family.emma": "my grandma Emma, my grandmother",
    "family.blue": "my dog Blue, my pet husky",
    "friends.jay": "my best friend and closest buddy Jay",
    "other_characters.adam": "Adam, my sister's boyfriend",
    "other_characters.zion": "Zion, who built, made and created me",
    "other_characters.willie": "Aunt Willie, my neighbor next door",
    "boundaries.avoid": "politics, elections, religion and God",
}

NUMBERS = [
    "zero", "one", "two", "three", "four", "five", "six",
    "seven", "eight", "nine", "ten", "eleven", "twelve",
]  # fmt: skip

# Lines Levi already says about himself, and what else they answer.
LINES = {
    "career": [],
    "daily": ["what I'm doing now"],
    "home": ["where I live"],
    "personality": ["describe myself"],
}

# Entries whose story list has a different name.
STORIES = {"jay": "friends"}


def load_character(path=PERSONA):
    kit = yaml.safe_load(path.read_text(encoding="utf8"))
    return {
        "character": (
            f"You are Levi, talking on the phone. {kit['identity']} {kit['style']} "
            "Reply in one or two short spoken sentences. Never use lists, emoji or numbers. "
            "Use the notes when they fit. If they don't, react to what the caller said."
        ),
        "examples": kit["examples"],
        "notes": build_notes(kit),
    }


def spell(text):
    """Digits are blocked in replies, so write whole numbers up to twelve as words."""
    return re.sub(r"(?<![\d:.])(?:1[0-2]|\d)(?![\d:]|\.\d)", lambda m: NUMBERS[int(m[0])], text)


def build_notes(kit):
    """Each note has the phrases it is found by and the text Levi draws on."""
    name = kit["identity_details"]["name"]
    notes = [{"about": ["my name", "who I am"], "text": f"I'm {name}, a virtual pop singer."}]
    notes += [
        {"about": [*about, line], "text": spell(line)}
        for section, about in LINES.items()
        for line in kit["stories"].get(section, [])
    ]
    for section in SECTIONS:
        for key, text in kit.get(section, {}).items():
            about = ABOUT.get(f"{section}.{key}", f"my {key.replace('_', ' ')}")
            # Levi's own words suit a small model better than a description of him.
            said = kit["people"].get(key) or " ".join(kit["stories"].get(STORIES.get(key, key), []))
            notes.append({"about": about.split(", "), "text": spell(said or text)})
    return notes
