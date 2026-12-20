# Levi — The Late-Night Line

A Voice-First NPC for the [Twilio Voice AI Hackathon](https://twilio.devpost.com/) (Track 2).

**Levi is a fictional pop singer who lives on a phone line.** You call him like a friend who happens to be a musician. He improvises, he remembers you, his own story moves forward between calls, and sometimes he turns your story into a line he sings.

Built on Twilio Conversation Relay + a Python state machine ("the director") + a plug-and-play persona kit.

## Where things are

| Path | What |
|---|---|
| `docs/` | The team handbook: architecture, character bible, component dossiers, ADRs, runbook, feedback loop, cost model, plan. Serve with `mkdocs serve`. |
| `personas/levi/` | The character, as data: persona spine, lore, dated storyline, line banks, bits, genre packs, fallback mode. |
| `personas/_schema/` | JSON Schemas every persona kit must pass. |
| `tests/transcripts/` | 29 adversarial regression transcripts (interrupters, jailbreakers, returning callers…). |
| `scripts/` | `kit_check.py`, `transcripts_check.py`. |

## Quick start

```bash
uv venv && source .venv/bin/activate
uv pip install -r requirements-docs.txt -r requirements-dev.txt
make kit-check transcripts-check
mkdocs serve     # http://127.0.0.1:8000 — start at "Start Here"
```

The engine (`app/`, `sim/`, `web/`) lands in Milestone M1 — see `docs/plan/milestones.md`.

## Rules we never break

- Secrets only in `.env` (git-ignored). Copy `.env.example`. Rotate any key that leaks.
- No real song lyrics anywhere in this repo, tests included.
- Persona, mode, LLM, music and voice are swapped by config, not code.
