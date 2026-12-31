import yaml

from levi import notes


def test_every_section_entry_becomes_a_note():
    kit = yaml.safe_load(notes.PERSONA.read_text(encoding="utf8"))
    loaded = notes.load_character()
    keys = {f"{section}.{key}" for section in notes.SECTIONS for key in kit[section]}
    lines = [line for section in notes.LINES for line in kit["stories"][section]]
    assert len(loaded["notes"]) == len(keys) + len(lines) + 1
    assert set(notes.ABOUT) == keys
    assert all(note["about"] and note["text"] for note in loaded["notes"])
    assert loaded["examples"] == kit["examples"]
    assert kit["identity"] in loaded["character"] and kit["style"] in loaded["character"]


def test_levis_own_words_come_first():
    texts = [note["text"] for note in notes.load_character()["notes"]]
    assert any(text.startswith("Mary's my mom.") for text in texts)
    assert any(text.startswith("Jay's my best friend") for text in texts)


def test_a_changed_or_new_entry_is_picked_up(tmp_path):
    kit = yaml.safe_load(notes.PERSONA.read_text(encoding="utf8"))
    kit["career_details"] = {"first_gig": "The laundromat on Loop Street."}
    path = tmp_path / "levi.yaml"
    path.write_text(yaml.safe_dump(kit), encoding="utf8")
    new = {"about": ["my first gig"], "text": "The laundromat on Loop Street."}
    assert new in notes.load_character(path)["notes"]


def test_spell():
    assert notes.spell("Up at 10, 2 dogs. From 9:15 to 1.") == (
        "Up at ten, two dogs. From 9:15 to one."
    )
    assert (
        notes.spell("Version 3.5, 120 songs, 4 to 7:30") == "Version 3.5, 120 songs, four to 7:30"
    )
