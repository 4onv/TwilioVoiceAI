# Decision protocol: propose → ADR → disagree-and-commit

**Why you should care:** in a 6-week hackathon, the most expensive thing isn't a wrong decision. It's an **undecided** one that four people argue about for a week while building in different directions. This protocol turns disagreement into a document and a deadline.

## Which decisions need this

| Size | Examples | Process |
|---|---|---|
| **Small** (one lane, reversible in < 1 day) | A variable name; a line in `lines/wait.yaml`; a test helper | The lane owner decides. Note it in the PR. |
| **Medium** (crosses a lane contract, or affects the rubric) | A new event type; a new scene; changing the stage-direction format; a new boundary | Short ADR-lite in the PR description, plus approval from **one reviewer from the affected lane** |
| **Large** (architecture, budget, product identity) | Stack, memory approach, hosting, music tiers, persona identity | **Full ADR** ([template](../adr/000-template.md)) |

## The flow for a full ADR

```mermaid
flowchart TB
  p[Propose<br/>open ADR PR] --> d[Discuss async<br/>48 h max]
  d --> m{Consensus?}
  m -->|yes| acc[Accept & merge]
  m -->|no| tb[15-min call<br/>evidence only]
  tb --> dec[Decider rule picks]
  dec --> acc
  acc --> c[Everyone commits<br/>dissent recorded]
  c -.new evidence later.-> p
```

1. **Propose:** anyone opens an ADR PR with context, options, trade-offs, a proposed decision, and the reversal cost.
2. **Discuss (48 h max):** comments must cite evidence (docs, spike results, transcripts, metrics). Preferences count, but they have to be labeled as preferences.
3. **Decide:**
    - Consensus → merge.
    - No consensus → a 15-minute call. Each position gets 3 minutes. Then the **decider rule** applies: the **owner lane of the most-affected component** decides. For product-identity questions (persona, tone, boundaries), Lane A decides. For budget questions, Lane D decides.
4. **Disagree and commit:** dissent goes in the ADR's "Consequences" section, by name if the person wants that. After merge, everyone builds as decided. Re-litigating needs **new evidence**, not the same argument again.

## Timeboxes that matter

- Spike results decide ADR-003/005/006, so spikes have hard end dates ([Plan](../plan/milestones.md)).
- **After the validation gate (Jan 10)**, large decisions need a unanimous vote. Late churn kills demos.
- **After the feature freeze (Jan 19)**, only bug fixes are allowed.
