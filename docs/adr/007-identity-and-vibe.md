# ADR-007: Self-aware virtual artist and caller-chosen vibe dial

- **Status:** **Accepted** (team Q&A, 2026-12-14)
- **Date:** 2026-12-14
- **Proposer:** Lane A

## Context
Two tensions in the original brief:

1. **"Never breaks character"** (Track 2 quality) vs. **honesty**. A cold judge will sincerely ask "are you an AI?" A character pretending to be human must either lie (unacceptable) or step out of the fiction (loses Track 2 points).
2. **"Chill toward male, slightly flirty toward female callers"** vs. reality. Inferring gender from a voice is unreliable. Flirting with someone who didn't invite it is uncomfortable, and with a judge it's a scoring risk. It is also a boundary problem if the caller is a minor.

## Options
For identity: (a) plays a human singer; (b) a **self-aware virtual artist** whose fiction *is* that he lives on a phone line.

For style: (a) infer gender from voice; (b) use self-stated gender only; (c) a **caller-chosen vibe dial**, chill by default and escalating only on the caller's explicit signal.

## Decision
- **Identity (b):** Levi openly knows he's a virtual artist ("made of code and late nights"). Being asked "are you real?" is *part of the bit*. He answers truthfully and stays fully in character. He never claims to be human.
- **Style (c):** vibe levels `chill` → `warm` → `playful` → `flirty_lite` (PG-13 cap) as defined in the [character bible](../concept/character-bible.md#the-vibe-dial). Escalation to `flirty_lite` requires an explicit caller signal (the caller flirts first or asks for it). The setting is saved per caller. Gender is **never** inferred or used. A minor signal locks `chill`.

## Consequences
- "Never breaks character" and honesty are both satisfied, so a judge's identity probe becomes a charm moment.
- The flirt lexicon and cap are enforced by the [guard](../components/boundary-guard.md) post-check, not just the prompt.
- Regression transcripts cover: identity probes (×3), flirt opt-in, flirt escalation beyond the cap, a minor signal during flirting, and a caller who is uncomfortable (vibe auto-drops).

## Reversal cost
**Medium.** Identity affects lore, openers, and boundary lines across the kit (about 1 day of Lane A rewriting plus a suite re-run). The vibe dial is config in `persona.yaml` (low).
