# ADR-007: Self-aware virtual artist and caller-chosen vibe dial

- **Status** — Identity accepted on December 14. The prototype follows the [current boundaries](../concept/character-bible.md#hard-boundaries) for style.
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
- **Style (c), revised for the prototype.** Keep the tone friendly and never infer gender or flirt. A recognized under-18 disclosure triggers an adults-only sign-off. The [vibe dial](../concept/character-bible.md#the-vibe-dial) remains a proposal.

## Consequences
- "Never breaks character" and honesty are both satisfied, so a judge's identity probe becomes a charm moment.
- The persona defines the tone. The output filter rejects some unsafe phrases.
- Regression checks cover identity questions and age disclosures. More phrasing coverage is needed.

## Reversal cost
**Medium.** Identity affects lore, openers, and boundary lines across the kit (about 1 day of Lane A rewriting plus a suite re-run). The vibe dial is config in `persona.yaml` (low).
