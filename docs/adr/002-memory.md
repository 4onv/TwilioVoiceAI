# ADR-002: Memory approach

- **Status:** Proposed
- **Date:** 2026-12-14
- **Proposer:** Lane C

## Context
Remembering callers is central to Track 2 and to the brief ("perform the same song again", "a more personal relationship over time"). The reference memory repo ([conversational-agent-memory](https://github.com/kuroxx/conversational-agent-memory)) targets Agent Connect with Conversation Orchestrator + Conversation Memory. We chose CR ([ADR-001](001-voice-stack.md)).

## Options
1. **Twilio Conversation Memory.** Managed, and integrates with Orchestrator and Intelligence. Priced at $0.007 per memory recall ([pricing](https://www.twilio.com/en-us/pricing)), **billed against our $25**. Oriented toward TAC.
2. **Own lightweight store (SQLite) behind `MemoryPort`.** Structured tables that we design for exactly our needs (open loops, hooks, seen items). $0. Easy for anyone to inspect.
3. **Vector database / embeddings memory.** Semantic recall of arbitrary facts. More moving parts, an embedding cost, and it's harder to guarantee "never invent."

## Trade-offs
| Criterion | Twilio Memory | Own SQLite | Vector DB |
|---|---|---|---|
| Fits our structured needs (loops, hooks, seen-ids, stages) | Partial (generic) | **Exact** | Poor for structured data |
| Cost | $0.007/recall from the $25 | **$0** | Embedding API cost |
| Works with CR without TAC | Needs manual integration (unverified effort) | **Yes** | Yes |
| Debuggability for beginners | Console | **Open the file in any SQLite viewer** | Hard |
| "Uses more Twilio" optics | **Yes** | No | No |
| Privacy control (forget-me, hashing) | Twilio-managed | **Full** | Full |

## Decision
**Own SQLite store behind `MemoryPort`.** The variety engine needs per-caller seen-item sets and the replay feature needs exact song records; both are relational. A store we design is the simplest way to guarantee those. It costs $0 and every teammate can inspect it.

## Consequences
- We implement hashing, retention, and forget-me ourselves ([Memory](../architecture/memory.md#privacy-and-control)).
- SQLite runs on a single host, which is fine for a hackathon (≤ 3 concurrent calls).
- Optional stretch goal: a `TwilioMemoryAdapter` that mirrors `CallSummary` to Conversation Memory, *if* week-4 time and budget allow, for the Twilio-integration story in the write-up.

## Reversal cost
**Low.** A different store is another `MemoryPort` adapter, validated by the shared contract tests. About 1–2 dev-days.

## As built
Implemented in `levi/memory.py`: SQLite behind `MemoryPort`, keyed by `HMAC-SHA256(MEMORY_SECRET, phone number)`, with forget-me. The prototype stores an optional first name and topic in `profiles`. A separate opt-in stores one open mic ending ID in `shows` using the same caller key. Facts, open loops, hooks and seen items are not built. Ready to ratify.
