# Memory

> **Target design.** This page describes the plan, not the prototype. For what runs today, see [Built today vs target](../api/index.md#built-today-vs-target) and the [call lifecycle](../architecture.md).

**Why you should care:** "remembers past conversations" is a named Track 2 quality ([resources](https://twilio.devpost.com/resources)). It is also the single biggest reason anyone calls Levi twice. It's also where privacy mistakes happen, so the rules below are strict.

!!! newhere "New here? Hashing a phone number"
    We never store a caller's phone number. We store a **hash**: a scrambled fingerprint made with a secret key (the *pepper*). The same number always gives the same fingerprint, so we can recognise a returning caller, but the fingerprint can't be turned back into the number.

## What Levi remembers

| Record | Example | Written when | Read when |
|---|---|---|---|
| `CallerProfile` | name "Sam", nickname "Double-Shift", vibe `playful`, stage `regular`, call count 3, minor flag | `CHECK_IN`, vibe change, end of call | webhook (opener), `OPEN` |
| `Fact` | "works night shifts at a hospital", "has a dog named Biscuit" | `remember()` approved by director | stage direction (≤ 3 most relevant) |
| `OpenLoop` | "asked for Saturday off — ask if they got it" | `open_loop()` | `OPEN` → `FOLLOW_UP` |
| `Hook` | title, 4 lines, genre, structure, subject keywords, kind (`sung`/`spoken`) | `HOOK` performed | `REPLAY`, `friend`-stage B-side |
| `Track` | audio URL, hook id, model, seed, duration | `TRACK` ready | `REPLAY` |
| `SeenItems` | ids of openers, lore, bits, flavors, sign-offs heard | every use | variety engine |
| `CallSummary` | 2-sentence summary written by the LLM after the call, **only from the transcript** | after `END` (async) | next call's stage direction |

**Not remembered (refused by the director even if the LLM proposes it):** health conditions, financial details, exact addresses, other people's phone numbers, anything from a caller flagged as a possible minor.

## Read/write flow

```mermaid
flowchart TB
  subgraph Pickup
    A["POST /voice From=+1…"] --> H["hash = HMAC(pepper, From)"]
    H --> P{profile exists?}
    P -- no --> N[opener: new caller]
    P -- yes --> R[opener: returning / lapsed<br/>uses name + flavor]
  end
  subgraph During["During call"]
    T[caller turn] --> D[Director]
    D -->|tool proposal: remember / open_loop| F{director filter<br/>sensitive? minor? dup?}
    F -- allowed --> W[(write-through to SQLite)]
    F -- refused --> X[drop + log]
    D -->|stage direction| S[select ≤3 facts + 1 open loop + last summary]
    W --> S
  end
  subgraph After["After call"]
    E[END] --> Sum[LLM summary from transcript only] --> W2[(CallSummary)]
    E --> St[stage / call_count update] --> W2
  end
  R --> D
  N --> D
```

**Write-through, not end-of-call batch:** if the call drops, everything said so far is already saved. A reconnect ([gateway](../components/session-gateway.md)) reloads it.

## Privacy and control

- **"Forget me":** if the caller says "forget me" or "delete my data," Levi confirms in character and the director deletes the profile and all child records. This is tested in the regression suite.
- **Retention:** profiles untouched for 90 days are deleted. All data is deleted after the hackathon ([cleanup checklist](../cost/model.md#post-demo-cleanup-checklist)).
- **Judges:** a judge calling twice gets the returning-caller experience. That's the point, and it's why returning-caller quality is in the validation gate.

Decision record: [ADR-002 Memory approach](../adr/002-memory.md). Schema: [ADR-004](../adr/004-state-schema.md).
