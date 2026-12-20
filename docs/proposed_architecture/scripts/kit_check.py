"""Validate a persona kit: JSON Schemas + cross-file rules the schemas can't express.

Usage: python scripts/kit_check.py [persona_id ...]   (default: every folder in personas/ not starting with "_")
Exit code 0 = kit OK, 1 = problems found (printed).
"""
from __future__ import annotations

import json
import sys
from datetime import date, timedelta
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent
PERSONAS = ROOT / "personas"
SCHEMAS = PERSONAS / "_schema"
STORY_COVERAGE = (date(2026, 12, 14), date(2027, 2, 28))  # no gaps allowed in this range

FILE_SCHEMAS = {
    "persona.yaml": "persona.schema.json",
    "lore.yaml": "lore.schema.json",
    "storyline.yaml": "storyline.schema.json",
    "flavors.yaml": "flavors.schema.json",
    "bits.yaml": "bits.schema.json",
}
GLOB_SCHEMAS = {
    "lines/*.yaml": "lines.schema.json",
    "genres/*.yaml": "genre.schema.json",
    "modes/*.yaml": "mode.schema.json",
}


def load_yaml(path: Path):
    with path.open(encoding="utf-8") as fh:
        return _dates_to_str(yaml.safe_load(fh))


def _dates_to_str(node):
    """YAML turns 2026-12-14 into a date object; schemas (and the engine) treat dates as ISO strings."""
    if isinstance(node, date):
        return node.isoformat()
    if isinstance(node, dict):
        return {k: _dates_to_str(v) for k, v in node.items()}
    if isinstance(node, list):
        return [_dates_to_str(v) for v in node]
    return node


def schema(name: str) -> Draft202012Validator:
    return Draft202012Validator(json.loads((SCHEMAS / name).read_text(encoding="utf-8")))


def collect_ids(node, out: list[str]) -> None:
    """Every dict with an 'id' key contributes that id (lines, lore, beats, bits, flavors, structures excluded)."""
    if isinstance(node, dict):
        if "id" in node and isinstance(node["id"], str) and "lines" not in node:
            out.append(node["id"])
        for value in node.values():
            collect_ids(value, out)
    elif isinstance(node, list):
        for value in node:
            collect_ids(value, out)


def check_kit(kit_dir: Path) -> list[str]:
    errors: list[str] = []
    docs: dict[str, object] = {}

    # 1. schema validation
    for fname, sname in FILE_SCHEMAS.items():
        path = kit_dir / fname
        if not path.exists():
            errors.append(f"missing {fname}")
            continue
        data = load_yaml(path)
        docs[fname] = data
        for err in schema(sname).iter_errors(data):
            errors.append(f"{fname}: {'/'.join(map(str, err.path)) or '<root>'}: {err.message}")
    for pattern, sname in GLOB_SCHEMAS.items():
        files = sorted(kit_dir.glob(pattern))
        if not files and not pattern.startswith("modes"):
            errors.append(f"no files match {pattern}")
        for path in files:
            data = load_yaml(path)
            rel = str(path.relative_to(kit_dir))
            docs[rel] = data
            for err in schema(sname).iter_errors(data):
                errors.append(f"{rel}: {'/'.join(map(str, err.path)) or '<root>'}: {err.message}")

    persona = docs.get("persona.yaml") or {}

    # 2. ids unique across the kit (genre packs excluded: their ids are genre names)
    ids: list[str] = []
    for rel, data in docs.items():
        if not rel.startswith(("genres/", "modes/", "persona.yaml")):
            collect_ids(data, ids)
    dupes = sorted({i for i in ids if ids.count(i) > 1})
    if dupes:
        errors.append(f"duplicate ids: {', '.join(dupes)}")

    # 3. every boundary has at least one in-voice line
    boundary_lines = (docs.get("lines/boundaries.yaml") or {}).get("groups", {})
    for b in persona.get("boundaries", []):
        if not boundary_lines.get(b):
            errors.append(f"boundary '{b}' has no line in lines/boundaries.yaml")

    # 4. every genre declared in persona has a pack, default genre included
    packs = {p.stem for p in (kit_dir / "genres").glob("*.yaml")}
    music = persona.get("music", {})
    for g in music.get("genres", []):
        if g not in packs:
            errors.append(f"genre '{g}' declared in persona.yaml but genres/{g}.yaml is missing")
    if music.get("default_genre") not in packs:
        errors.append("music.default_genre has no genre pack")

    # 5. storyline covers every day in the coverage range
    story = docs.get("storyline.yaml") or {}
    covered: set[date] = set()
    for w in story.get("windows", []):
        start, end = _as_date(w["start"]), _as_date(w["end"])
        if end < start:
            errors.append(f"storyline window {w['id']} ends before it starts")
            continue
        d = start
        while d <= end:
            covered.add(d)
            d += timedelta(days=1)
    d, gaps = STORY_COVERAGE[0], []
    while d <= STORY_COVERAGE[1]:
        if d not in covered:
            gaps.append(d.isoformat())
        d += timedelta(days=1)
    if gaps:
        errors.append(f"storyline gaps ({len(gaps)} days), first: {gaps[0]}")

    # 6. lore pool depth per stage (freshness)
    lore = (docs.get("lore.yaml") or {}).get("items", [])
    for stage, minimum in (("stranger", 8), ("regular", 8), ("friend", 6)):
        n = sum(1 for item in lore if item.get("stage") == stage)
        if n < minimum:
            errors.append(f"lore: only {n} '{stage}' items (need >= {minimum} for freshness)")

    # 7. opener pools deep enough for the no-repeat window (5)
    openers = (docs.get("lines/openers.yaml") or {}).get("groups", {})
    for group in ("new", "returning"):
        if len(openers.get(group, [])) < 6:
            errors.append(f"openers.{group}: need >= 6 lines for a 5-call no-repeat window")

    return errors


def _as_date(value) -> date:
    return value if isinstance(value, date) else date.fromisoformat(str(value))


def main(argv: list[str]) -> int:
    targets = argv or sorted(p.name for p in PERSONAS.iterdir() if p.is_dir() and not p.name.startswith("_"))
    failed = False
    for pid in targets:
        errors = check_kit(PERSONAS / pid)
        if errors:
            failed = True
            print(f"✗ {pid}: {len(errors)} problem(s)")
            for e in errors:
                print(f"   - {e}")
        else:
            print(f"✓ {pid}: kit OK")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
