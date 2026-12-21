# ADR-004: State and data schema

- **Status:** Proposed
- **Date:** 2026-12-14
- **Proposer:** Lane B + Lane C

## Context
Two kinds of state exist: **per-call session state** (scene, history, timers), which lives in memory for minutes, and **per-caller memory**, which lives in SQLite for weeks. Lanes B and C build against both in parallel, so the schema is the contract between them and must be fixed early.

## Options
1. **Free-form JSON blobs** (one `profile_json` per caller). Fast to start, but hard to query ("find the song about the dog") and easy to corrupt.
2. **Relational tables + typed Python models** (pydantic). A little more upfront work. Queryable, testable, and migratable.
3. **Event-sourced** (rebuild memory from the event log). Elegant, but overkill and slow to learn.

## Decision
**Option 2.** Typed pydantic models for session state; relational SQLite tables for memory.

### Session state (in-process, not persisted except via events)
```python
class Session(BaseModel):
    call_sid: str
    caller_hash: str
    persona_id: str
    mode: Literal["default", "spoken-word"]
    scene: Literal["OPEN","CHECK_IN","FOLLOW_UP","HANG","HOOK","REPLAY","TRACK","WIND_DOWN","END"]
    vibe: Literal["chill","warm","playful"] = "chill"
    history: list[Turn]                # truncated to what the caller heard
    slots: StorySlots                  # subject, people (first names only), mood, details[], genre_hint
    picks: VarietyPicks
    moments: set[str]
    memory_events: list[MemoryEvent]
    silence_strikes: int = 0
    started_at: float
    last_levi_end_at: float | None
```

### Memory tables (SQLite)
```sql
CREATE TABLE caller (
  caller_hash TEXT PRIMARY KEY, name TEXT, nickname TEXT,
  vibe TEXT DEFAULT 'chill', stage TEXT DEFAULT 'stranger',
  call_count INTEGER DEFAULT 0, minor_flag INTEGER DEFAULT 0,
  first_seen TEXT, last_seen TEXT
);
CREATE TABLE fact (id TEXT PRIMARY KEY, caller_hash TEXT REFERENCES caller ON DELETE CASCADE,
  kind TEXT, text TEXT, created_at TEXT, source_call TEXT);
CREATE TABLE open_loop (id TEXT PRIMARY KEY, caller_hash TEXT REFERENCES caller ON DELETE CASCADE,
  topic TEXT, ask_next_time INTEGER, status TEXT, outcome TEXT, created_at TEXT, closed_at TEXT);
CREATE TABLE hook (id TEXT PRIMARY KEY, caller_hash TEXT REFERENCES caller ON DELETE CASCADE,
  title TEXT, lines_json TEXT, subject_keywords TEXT, genre TEXT, structure TEXT,
  kind TEXT CHECK (kind IN ('sung','spoken')), created_at TEXT, source_call TEXT);
CREATE TABLE track (id TEXT PRIMARY KEY, caller_hash TEXT REFERENCES caller ON DELETE CASCADE,
  hook_id TEXT REFERENCES hook, audio_id TEXT, model_id TEXT, seed INTEGER, duration_ms INTEGER,
  status TEXT, created_at TEXT);
CREATE TABLE seen_item (caller_hash TEXT REFERENCES caller ON DELETE CASCADE, item_id TEXT,
  kind TEXT, seen_at TEXT, PRIMARY KEY (caller_hash, item_id, seen_at));
CREATE TABLE call_summary (call_sid TEXT PRIMARY KEY, caller_hash TEXT REFERENCES caller ON DELETE CASCADE,
  summary TEXT, win_condition_met INTEGER, created_at TEXT);
```

**Migrations:** numbered SQL files in `app/memory/migrations/`, applied at boot.

## Consequences
- Lane C owns the tables; Lane B owns `Session`. Changing either requires a PR tagged for the other lane.
- `ON DELETE CASCADE` makes forget-me a single delete (also tested).

## Reversal cost
**Medium** after week 3, when real dogfood data exists (migration needed). **Low** before then.

## As built (Dec 21)
The prototype is much smaller than this schema. `Session` in `levi/director.py` holds one call's state, with six scenes: `OPEN`, `CHECK_IN`, `FOLLOW_UP`, `HANG`, `WIND_DOWN` and `END`. Persistent memory is one `profiles` table (`id`, `name`, `topic`). `HOOK`, `REPLAY`, `TRACK`, vibe, picks and the relational tables above are target design. See [Built today vs target](../api/index.md#built-today-vs-target).
