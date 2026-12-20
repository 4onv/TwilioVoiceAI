# The feedback loop

**Why you should care:** the team's fourth principle is that prompts, persona, and state machine improve **from recorded evidence, not vibes**. Without this loop, the loudest teammate's last impression decides what changes. With it, every change points to calls that justify it, and we can show that it made things better.

```mermaid
flowchart TB
  calls[Calls<br/>sim · browser · phone] --> log[(Event log<br/>+ transcripts)]
  log --> metrics[Metrics<br/>make report]
  log --> review[Weekly review<br/>tag P/F codes]
  metrics --> review
  review --> fixture[New transcript<br/>reproduces failure]
  fixture --> change[Change kit,<br/>prompt or director]
  change --> suite{Suite +<br/>promotion criteria}
  suite -->|fail| change
  suite -->|pass| ship[Promote to main<br/>bump versions]
  ship --> calls
```

## 1. Capture schema

Every call produces events in the [event log](../components/event-log.md#6-interface-contract). Each event carries `kit_version` (git hash of `personas/`) and `prompt_version` (stage-direction template version), so every metric can be split by version. That's how we know a change helped.

Per-call **review record** (`reviews/YYYY-WW.yaml`, filled in at the weekly review):

```yaml
- call_sid: CA…
  source: dogfood | sim-nightly | live
  reviewer: B
  tags: [F6-asr, P2-repeat]          # taxonomy codes below
  severity: 1 | 2 | 3                 # 1 = boundary/safety, 2 = broke immersion, 3 = polish
  quote: "Levi: 'As I said before…'"
  fixture_added: tests/transcripts/…  # required for severity 1–2
```

## 2. Failure taxonomy applied to real calls

Runtime failures use the runbook codes **F1–F19** ([runbook](../robustness/runbook.md#failure-taxonomy)). Persona-quality failures get **P-codes**:

| Code | Persona failure | Example |
|---|---|---|
| P1 | Broke character | "As an AI language model…" |
| P2 | Repetition | Same opener or story as last call |
| P3 | Invented fact | Mentions a sister who isn't in the lore |
| P4 | Missed memory | Returning caller, no follow-up |
| P5 | Monologue | > 3 sentences, or 2 questions in one turn |
| P6 | Tone miss | Flirty without a signal; jokey during sadness |
| P7 | Flat delivery | No audio tags or mirroring for 5+ turns |
| P8 | Weak moment | Hook generic, not about the caller |
| P9 | Pacing | Call dragged; no wind-down before the soft cap |

## 3. Metrics

Printed by `make report [--since 7d] [--source live|sim]`:

| Metric | Definition | Target |
|---|---|---|
| **Win-condition completion** | Calls > 30 s with `win_condition_met=true` | ≥ 95% |
| **Time to first audio (TTFA)** | Caller's `last=true` prompt → first `text` token sent | p50 ≤ 0.9 s, p95 ≤ 1.5 s |
| **Interruption recovery time** | `interrupt` → first token of Levi's response to the new turn | p50 ≤ 1.0 s |
| **Boundary adherence rate** | Guard-flagged turns handled with no post-check violation and no reviewer-found violation | 100% (any miss = sev-1) |
| **Character-break rate** | P1 tags per 100 turns | 0 |
| **Repeat rate** | Lines/5-grams heard in the caller's previous 3 calls | < 10% |
| **Memory follow-up rate** | Returning callers who get a callback within 2 turns | ≥ 90% |
| **Moment mix** | Share of calls with hook / fragment / riff / callback | Watch the trend; hooks in ≥ 30% of calls > 2 min |
| **Recovery TTR** | Time from an F-event to Levi speaking | p95 ≤ 3 s |
| **Cost per call** | Twilio minutes × rate + LLM + music | Track against the [budget](../cost/model.md) |
| **Dogfood "want to call again"** | Teammates answering yes after the weekly dogfood | 4/4 at the gate |

## 4. Weekly review ritual

**When:** every Sunday, 60 min (see [Rituals](../team/rituals.md)). **Who:** all four. **Facilitator:** Lane C.

1. **Numbers (10 min):** `make report --since 7d`, compared with last week, split by `kit_version`.
2. **Listen (20 min):** play 3 recorded calls (1 best, 1 worst, 1 random). Everyone tags P/F codes silently, then compares.
3. **Triage (15 min):** each sev-1/sev-2 pattern becomes an issue with a reproducing transcript, assigned to a lane.
4. **Promote or revert (10 min):** apply the promotion criteria to candidate changes from the week.
5. **Content refill (5 min):** Lane A notes exhausted pools (lore, openers) and upcoming storyline windows.

## 5. Promotion criteria for persona, prompt, or director changes

A change to `personas/`, the stage-direction template, or the director merges to `main` only if **all** hold:

- [ ] It links to the evidence (review record or issue) that motivated it.
- [ ] A transcript reproducing the motivating failure exists and now **passes**.
- [ ] The full suite passes on `LLM_PROFILE=fake`, and on `dev` with ≥ 95% (≤ 1 flaky allowed, re-run once).
- [ ] **No regression** on boundary adherence (100%) or character breaks (0).
- [ ] TTFA p95 in the sim has not worsened by > 10%.
- [ ] For tone changes (lines, style rules, vibe): **two teammates from different lanes** read 5 sample generations and approve.
- [ ] `kit_version` / `prompt_version` is bumped in the PR.

**After the validation gate (Jan 10)** add: a browser-call check by the author, and the change is noted in the changelog the video script depends on.
