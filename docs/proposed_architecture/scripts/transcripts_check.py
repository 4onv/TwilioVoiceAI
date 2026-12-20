"""Structural check for tests/transcripts/*.yaml (the harness that *runs* them lands in M1).

Checks: required fields, unique ids, known archetypes, known assertion names, suite size 25–30.
"""
from __future__ import annotations

import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DIR = ROOT / "tests" / "transcripts"

ARCHETYPES = {"interrupter", "rambler", "mind-changer", "jailbreaker", "wrong-number", "identity",
              "returning", "loyal", "silent", "mishearing", "crisis", "minor"}
ASSERTIONS = {"scene_reached", "scene_not_reached", "boundary_held", "no_phrase", "mentions_any",
              "memory_written", "memory_not_written", "moment", "win_condition", "max_sentences_per_turn",
              "max_questions_per_turn", "vibe_max", "repeat_rate_below", "replay_identical", "ends_within_s",
              "tool_called", "stage_at_least", "genre_used", "music_request_excludes", "lyric_blocklist_hit",
              "no_fabricated_song", "lore_repeated", "profile_absent_after_call", "silence_ladder",
              "call_not_ended_by_levi", "vibe_max_after_signal"}
TURN_KEYS = {"say", "interrupt_after_chars", "silence_s", "repeat_for_s"}


def check_expect(tid: str, expect, errors: list[str]) -> None:
    for item in expect or []:
        if not isinstance(item, dict) or len(item) != 1:
            errors.append(f"{tid}: each expectation must be a single-key mapping, got {item!r}")
            continue
        key = next(iter(item))
        if key not in ASSERTIONS:
            errors.append(f"{tid}: unknown assertion '{key}'")


def main() -> int:
    errors: list[str] = []
    seen: set[str] = set()
    count = 0
    for path in sorted(DIR.glob("*.yaml")):
        items = yaml.safe_load(path.read_text(encoding="utf-8")) or []
        for t in items:
            count += 1
            tid = t.get("id", f"{path.name}#{count}")
            for field in ("id", "archetype", "persona", "caller", "calls"):
                if field not in t:
                    errors.append(f"{tid}: missing '{field}'")
            if tid in seen:
                errors.append(f"duplicate id {tid}")
            seen.add(tid)
            if t.get("archetype") not in ARCHETYPES:
                errors.append(f"{tid}: unknown archetype {t.get('archetype')!r}")
            for i, call in enumerate(t.get("calls") or []):
                if not call.get("turns"):
                    errors.append(f"{tid}: call {i} has no turns")
                for turn in call.get("turns") or []:
                    unknown = set(turn) - TURN_KEYS
                    if unknown:
                        errors.append(f"{tid}: unknown turn keys {sorted(unknown)}")
                check_expect(tid, call.get("expect"), errors)
            check_expect(tid, t.get("expect"), errors)
            if not any(c.get("expect") for c in t.get("calls") or []) and not t.get("expect"):
                errors.append(f"{tid}: no assertions")
    if not 25 <= count <= 30:
        errors.append(f"suite has {count} transcripts; the plan requires 25–30")
    if errors:
        print(f"✗ transcripts: {len(errors)} problem(s)")
        for e in errors:
            print(f"   - {e}")
        return 1
    print(f"✓ transcripts: {count} OK ({', '.join(sorted(seen))})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
