# ADR-006: Music tiers and budget profiles

- **Status:** Proposed. The team votes `free` vs `paid` by Dec 20; the architecture supports both.
- **Date:** 2026-12-14
- **Proposer:** Lane B

## Context
The team decided **the persona is the product and music is the easter egg**, appearing when earned or requested. The non-Twilio budget is either **$0** or **≤ $30**, to be settled by the team. ElevenLabs Music is **paid-plan only** ([streaming guide](https://elevenlabs.io/docs/eleven-api/guides/how-to/music/streaming)), costs $0.15 per generated minute ([pricing](https://elevenlabs.io/pricing/api)), and `music_v1` is **deprecated on 2027-01-31**, inside the judging window ([notice](https://elevenlabs.io/docs/api-reference/music/compose)).

## Options
1. **Music API at the core.** Every song is a produced track. Expensive, slow (unverified latency), and turns Levi into a vending machine. Rejected by the team's re-centering.
2. **TTS-only singing.** T0 fragments and T1 hooks via ElevenLabs v3/v4 audio tags inside CR. $0, instant. Quality is unverified (spike S1).
3. **Tiered (T0/T1 always + T2 optional) behind `MusicPort`.** The free profile gets option 2; the paid profile adds rare produced tracks.

## Decision
**Option 3, with two profiles selected by `BUDGET_PROFILE`:**

| Profile | T0 fragment | T1 hook | T2 track | Non-Twilio cost |
|---|---|---|---|---|
| `free` | ✔ | ✔ | ✘ (`NoMusic` adapter) | **$0** (LLM on the free tier) |
| `paid` | ✔ | ✔ | ✔ ≤ 1/caller/day, ≤ 3/day global, ≤ 45 s, `music_v2_5` | ElevenLabs Starter ($6/mo; $1 first month per [pricing](https://elevenlabs.io/pricing)) Dec–Jan, upgraded only if spike S2 shows need. Hard cap **$30 total** including the demo LLM. |

If spike S1 shows TTS singing sounds bad on the phone, T0/T1 switch to **spoken-word delivery** (rhythmic, poet-style). That is the same overlay as the [fallback](../concept/persona-kit.md#fallback-overlay), and is also a config change.

## Consequences
- The `paid` profile needs an ElevenLabs API key and a monthly spending check by Lane D.
- T2 is never on the critical path of any scene; every T2 failure falls back to T1 ([music engine](../components/music-engine.md)).
- Demo video: if `paid`, record one T2 moment; if `free`, the video centres on a T1 hook plus the replay on a second call.

## Reversal cost
**Low.** Switching profiles is one env var. Removing T2 entirely deletes one adapter.

## As built (Dec 21)
Nothing is built. Song requests get a spoken reply and there is no music port. The budget vote has no recorded result.
