# ADR-003: LLM provider and the dev → demo model ladder

- **Status:** Proposed. Model ids are fixed after spike **S3** (week 0–1).
- **Date:** 2026-12-14
- **Proposer:** Lane B

## Context
LLM costs aren't covered by the Twilio credit ([resources](https://twilio.devpost.com/resources)). The non-Twilio budget is **$0 or ≤ $30** depending on the team's vote ([ADR-006](006-music-tiers.md)). Levi needs (a) a low first-token latency, (b) good comic timing and lyric craft, (c) reliable instruction-following on stage directions, and (d) tool calling. Twilio recommends "smaller, cheaper models while you iterate… switch to your production model when you record your demo."

## Options (rungs)
| Rung | Use | Candidate | Cost |
|---|---|---|---|
| `fake` | CI, unit tests, deterministic sim | Scripted `FakeProvider` | $0 |
| `dev` | Daily sim runs, dev calls | A Gemini Flash-class model on the free tier (Gemini starter is Python, [repo](https://github.com/rishabkumar7/twilio-cr-gemini-python)) | $0 within free-tier limits (**assumption**: limits to be confirmed in S3) |
| `demo` | Demo recording, judging window | The best model in S3's blind persona test that meets p95 first-token ≤ 1.2 s and stays under the budget (candidates: a Gemini Pro/Flash tier, Claude Sonnet/Haiku class, an OpenAI mini class) | Estimated < $5 total at our call volume; confirmed in S3 |

## Spike S3 (Lane B, by Dec 20)
Run the same 10 sim transcripts on 3 candidate demo models with the real stage directions. Measure first-token p50/p95, guard post-check rejection rate, and a **blind team rating** of "sounds like Levi" (1–5). Record the results in this ADR.

## Decision
**Provider-agnostic adapter, with three rungs: `fake` → `dev` (free tier) → `demo` (chosen by S3).** The rung is selected only by `LLM_PROFILE`. A **backup model** (a different provider than the primary) is configured for failover ([phrasing LLM](../components/phrasing-llm.md#5-when-it-fails-at-runtime)).

## Consequences
- Prompts must not rely on one vendor's quirks. Stage directions are plain text, and tools use a neutral schema that is translated per provider.
- Demo behavior can differ from dev, so the full regression suite runs on the `demo` rung before the validation gate and before recording.
- Spending limits must be set in each provider's console (a hard monthly cap where offered).

## Reversal cost
**Low.** It's one env var. The cost of a switch is re-running the suite and re-tuning lines that relied on the old model's style (about half a day).

## As built (Dec 21)
`LLM_PROFILE` accepts `fake`, `dev` and `demo`. `fake` uses scripted replies. `dev` and `demo` both call Gemini, so the rungs do not differ yet. There is no backup provider. Model ids are still not fixed (spike S3 has no recorded result).
