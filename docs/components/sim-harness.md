# Simulation harness & regression runner

> **Status: partly built.** `python -m levi.sim` and `tests/transcripts.yaml` (22 scenarios) run through the real director. The draft fixture format and the scoring runner are not built.

## 1. Purpose
Runs full Levi conversations **in text** (interactive, or from scripted transcripts) through the real director, character core, guard, and memory, with a fake Conversation Relay, and scores them against assertions.

## 2. In plain words
It's the **rehearsal room**. Before anyone pays for a phone call, Levi rehearses dozens of tricky conversations in text: the interrupter, the jailbreaker, the loyal fan calling for the eighth time. A checklist marks each rehearsal pass or fail.

## 3. Why it exists
- **Cost discipline:** iterating on persona in text is free. Twilio's own advice is "iterate on your prompt or persona in text… call it later" ([resources](https://twilio.devpost.com/resources)).
- **The validation gate** depends on it: concept commitment requires the [adversarial suite](../feedback/regression-suite.md) to pass.
- It's the **contract between lanes**. Lane A writes transcripts, Lane B makes them pass, and Lane C reports the metrics.

## 4. If it didn't exist
Every change needs a phone call to test. Forty test calls a week at about 3 minutes each costs roughly $9.50 a week, and the $25 is gone by week 3. And because phone tests are slow, people test less, so regressions slip into the demo.

## 5. When it fails at runtime
| | |
|---|---|
| **Blast radius** | Dev workflow only. |
| **Detection** | CI job failure; flaky-test tracker (the same transcript flips between pass and fail). |
| **Recovery** | Flaky with a real LLM → assertions should check *behavior* (scene reached, boundary held, memory written), not exact words. Run with `LLM_PROFILE=fake` in CI and the dev model nightly. |
| **TTR target** | Same day. |
| **Owner** | Lane C |

## 6. Interface contract
- **CLI:** `make sim [CALLER=…]`, `make sim-suite [FILTER=…] [LLM_PROFILE=fake|dev|demo]`.
- **Transcript fixture format:** see `docs/proposed_architecture/tests/transcripts/README.md`. Fields: `id`, `persona`, `archetype`, `caller` (synthetic id + pre-seeded memory), `turns` (caller lines, optional `interrupt_after_chars`, `silence_s`), `expect` (assertions).
- **Assertions:** `scene_reached`, `boundary_held{id}`, `no_phrase`, `mentions_any`, `memory_written{kind}`, `moment{kind}`, `win_condition`, `max_turns`, `repeat_rate_below`, `vibe_max`.
- **Output:** pass/fail per transcript, plus the metrics table (the same metrics as live calls).

## 7. Owner + definition of done
**Lane C.** Done when: all 29 starter transcripts run in CI with the fake LLM in < 60 s; a nightly run against the dev model posts results to the team channel; `--voice-preview` is optional and not required for CI.
