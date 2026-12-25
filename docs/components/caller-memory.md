# Caller memory

> **Status: partly built.** `levi/memory.py` stores a first name and one topic, only after a spoken "yes". The open mic ending has a separate save question and table. Facts, open loops, hooks and seen items are target design.

## 1. Purpose
Stores and retrieves what Levi knows about each caller (profile, facts, open loops, hooks, tracks, seen items, call summaries), keyed by a hashed phone number, behind a `MemoryPort` interface.

## 2. In plain words
It's **Levi's notebook**. One page per caller, with the caller's name written in code. It holds what they told him, what he promised to ask about, and the songs they made together.

## 3. Why it exists
- "Remembers past conversations" is a Track 2 quality, and "sing my song again" is the original magic of the brief.
- The win condition's "memory written" half is stored here.

## 4. If it didn't exist
A judge calls on Feb 5, tells Levi about a job interview, and gets a hook about it. They call back on Feb 9 to test memory: *"Do you remember my song?"* Levi: *"I'd love to write you one!"* The judge notes "no memory," and the core Track 2 promise fails in front of the person scoring it.

## 5. When it fails at runtime
| | |
|---|---|
| **Blast radius** | One caller's continuity (read failure) or that caller's new memories (write failure). |
| **Detection** | DB exceptions; write latency > 200 ms; `memory.write` missing at `END`. |
| **Recovery** | Read failure → treat the caller as new but **do not overwrite** the existing profile; Levi says *"My notebook's being weird tonight, remind me your name?"* (in character). Write failure → queue writes in memory and retry every 5 s; on `END`, dump them to the event log for later replay (`make memory-replay`). DB corruption → restore the nightly backup. |
| **TTR target** | In-call: instant fallback. Backup restore ≤ 15 min. |
| **Owner** | Lane C |

## 6. Interface contract
```python
class MemoryPort(Protocol):
    def get_profile(self, caller_hash: str) -> CallerProfile | None
    def upsert_profile(self, p: CallerProfile) -> None
    def add_fact(self, caller_hash: str, fact: Fact) -> None
    def open_loop(self, caller_hash: str, loop: OpenLoop) -> None
    def close_loop(self, caller_hash: str, loop_id: str, outcome: str) -> None
    def save_hook(self, caller_hash: str, hook: Hook) -> None
    def save_track(self, caller_hash: str, track: Track) -> None
    def find_songs(self, caller_hash: str, query: str) -> list[Hook | Track]   # fuzzy
    def mark_seen(self, caller_hash: str, ids: list[str]) -> None
    def forget(self, caller_hash: str) -> None                                  # "forget me"
```
Schema: [ADR-004](../adr/004-state-schema.md). Flow: [Memory](../architecture/memory.md).

## 7. Owner + definition of done
**Lane C.** Done when: the adapter passes a shared contract test suite (so a Postgres adapter could replace SQLite); `forget()` deletes all child rows (tested); `find_songs` matches 8 of 10 paraphrased requests in the fixture set; the nightly backup job runs on the demo host.
