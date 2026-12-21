# Conversation state machine

> **Target design.** This page describes the plan, not the prototype. For what runs today, see [Built today vs target](../api/index.md#built-today-vs-target) and the [call lifecycle](../architecture.md).

**Why you should care:** this is "the brain." A character call is open-ended. Without a state machine there is nothing to stop the LLM from chatting forever, skipping the follow-up that makes returning callers feel remembered, or forgetting to wrap up before the cost cap. The machine doesn't script *what* Levi says. It decides *what the moment is for*.

!!! newhere "New here? States and scenes"
    A **state machine** is a list of situations (states) and the rules for moving between them. We call our states **scenes**, as in a film: each scene has a *goal* ("follow up on last call's open loop") and the LLM improvises the dialogue inside it.

## Scenes

```mermaid
stateDiagram-v2
  [*] --> OPEN
  OPEN --> CHECK_IN: new caller
  OPEN --> FOLLOW_UP: returning + open loop exists
  OPEN --> HANG: returning, no open loop
  CHECK_IN --> HANG: name + vibe captured (or skipped)
  FOLLOW_UP --> HANG: loop closed / deferred

  state HANG {
    [*] --> listen
    listen --> riff: caller shares story detail
    riff --> listen
    listen --> story_beat: lull & beat not told this call
    story_beat --> listen
    listen --> bit: lull & bit unlocked & not fatigued
    bit --> listen
  }

  HANG --> HOOK: caller asks to sing / moment earned
  HOOK --> HANG: performed (moment ✔)
  HANG --> REPLAY: "sing that song again"
  REPLAY --> HANG
  HOOK --> TRACK: "full version" & paid & under cap
  TRACK --> HANG: played / timed out (hook offered)

  HANG --> WIND_DOWN: soft cap or goodbye signal or 2 lulls
  HOOK --> WIND_DOWN: goodbye signal
  WIND_DOWN --> END: win condition met (or caller insists)
  END --> [*]

  note right of HANG
    Global interrupts from ANY scene:
    SILENCE · BARGE_IN · BOUNDARY · IDENTITY_Q
    INJECTION · CRISIS · ERROR · HARD_CAP
  end note
```

## Transition table

| From | Event / condition (decided in code) | To | Director side-effects |
|---|---|---|---|
| `OPEN` | `profile is None` | `CHECK_IN` | play 18+ notice (non-interruptible, first call only) |
| `OPEN` | profile has open loop with `ask_next_time=true` | `FOLLOW_UP` | stage direction includes loop topic |
| `CHECK_IN` | name captured or 2 turns elapsed | `HANG` | `remember(name)`; vibe = `chill` |
| `FOLLOW_UP` | caller answered or deflected | `HANG` | `close_loop` or `defer_loop` |
| `HANG` | intent `sing_request` or `hook_earned()` | `HOOK` | invoke hook writer |
| `HANG` | intent `replay_request` | `REPLAY` | memory lookup |
| `HOOK` | caller asks for full version ∧ `paid` ∧ under caps | `TRACK` | async compose |
| `TRACK` | ready ∨ 45 s timeout | `HANG` | `play` or apologise + keep generating for later |
| any | elapsed ≥ `CALL_SOFT_CAP_SECONDS` ∨ goodbye intent | `WIND_DOWN` | steer to the missing win-condition part |
| `WIND_DOWN` | win met ∨ caller insists ∨ +60 s | `END` | sign-off line, `end` message, flush memory |
| any | elapsed ≥ `CALL_HARD_CAP_SECONDS` | `END` | in-voice "they're kicking me out of the Booth" line |

**Intent detection** is a small classifier call (or keyword rules in the dev profile) that returns one label from a fixed set: `story`, `sing_request`, `replay_request`, `full_version`, `goodbye`, `identity_q`, `flirt_signal`, `boundary`, `injection`, `crisis`, `minor_signal`, `other`. The LLM labels the turn; **code** decides what the label does.

## Global interrupts

| Interrupt | Trigger | Handling | Returns to |
|---|---|---|---|
| `SILENCE` | No `prompt` for 8 s after Levi finished (our timer; CR sends nothing on silence) | 1st: soft nudge line. 2nd (+8 s): "still there?" 3rd (+10 s): warm goodbye → `END` | previous scene |
| `BARGE_IN` | `interrupt` message | Cancel generation, truncate history ([details](../architecture.md#voice-path)) | same scene |
| `BOUNDARY` | Guard flags input | In-voice redirect from `lines/boundaries.yaml` | `HANG` |
| `IDENTITY_Q` | "Are you real / AI / a person?" | Honest in-character answer ([ADR-007](../adr/007-identity-and-vibe.md)) | previous scene |
| `INJECTION` | Prompt-injection pattern | Treat as a bit, reveal nothing | previous scene |
| `CRISIS` | Recognized self-harm statement | Give the [scripted response](../api/modules.md#caller-safety) | Current scene |
| `MINOR_SIGNAL` | Recognized under-18 disclosure | Explain the age limit and sign off | `END` |
| `ERROR` | Any internal failure | Recovery line from `lines/recovery.yaml` ([runbook](../robustness/runbook.md)) | previous scene |
| `HARD_CAP` | Time limit | Goodbye line → `END` | — |

## Win condition

Checked in code before `END` for any call longer than 30 s:

```python
def win_condition(call) -> bool:
    memory_written = any(e.kind in {"fact", "loop_open", "loop_close", "stage_up", "vibe_saved", "hook_saved"}
                         for e in call.memory_events)
    moment_delivered = any(m in call.moments
                           for m in {"callback", "riff", "lore_reveal", "fragment", "hook", "replay", "track"})
    return memory_written and moment_delivered
```

If `WIND_DOWN` starts and the condition is false, the director steers:

- **No memory yet** → ask one light question whose answer is worth remembering ("What should I ask you about next time?"). That creates an open loop.
- **No moment yet** → deliver a **riff** on the caller's most distinctive word, or a **fragment**. Both are cheap and instant.

The event log records `win_condition_met` on every call. It is the north-star metric in the [feedback loop](../feedback/loop.md#3-metrics).
