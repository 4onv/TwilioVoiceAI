# Architecture Decision Records

**Why ADRs:** four people, six weeks, mixed experience. Without written decisions, the same debate happens three times, and the loudest or most persistent person wins instead of the best argument. An ADR settles a question **once**, records what we gave up, and says what it would cost to change our minds ([Decision protocol](../team/decision-protocol.md)).

!!! newhere "New here? Reading an ADR"
    Read **Context** (the problem), skim **Options**, then read **Decision** and **Reversal cost**. Reversal cost tells you how scared to be of changing it.

| ADR | Decision | Status | Reversal cost |
|---|---|---|---|
| [001](001-voice-stack.md) | Conversation Relay, not Agent Connect | Proposed → ratify in week 0 | Medium |
| [002](002-memory.md) | Own SQLite profile store behind `MemoryPort` | Proposed | Low |
| [003](003-llm-ladder.md) | Free-tier dev model → stronger demo model, behind an adapter | Proposed (model ids after spike S3) | Low |
| [004](004-state-schema.md) | Scene-based state + relational memory schema | Proposed | Medium |
| [005](005-hosting.md) | Laptop + ngrok for dev; always-on small host for demo and judging | Proposed (host after spike S4) | Low |
| [006](006-music-tiers.md) | T0/T1 always; T2 only in `paid` profile, via `MusicPort` | Proposed (budget after team vote) | Low |
| [007](007-identity-and-vibe.md) | Self-aware virtual artist; caller-chosen vibe dial | **Accepted** (team Q&A, 2026-12-14) | Medium |

Each ADR ends with an **As built** note. Where it differs from the decision, the code is the truth and the ADR is the plan. Status changes need a team decision ([protocol](../team/decision-protocol.md)).
