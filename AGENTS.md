# AGENTS.md

Levi is a voice-first virtual singer on a Twilio phone line. The repo holds a small working prototype and a larger target design. Know which one a page describes.

## Built vs target

| Kind | Where | Trust it for |
|---|---|---|
| Built | The code, then `docs/api/*`, `docs/guides/*`, `frontend/README.md`, `README.md` | What runs, wire formats, what a test proves |
| Target | `docs/architecture/*`, `components/*`, `concept/*`, `adr/*`, `cost/*`, `robustness/*`, `feedback/*`, `plan/*`, `team/*` | Direction only |

Code wins over docs. `docs/api/index.md` → "Built today vs target" is the status ledger; update it whenever a feature moves between the two.

## Reading order

1. `README.md`
2. `docs/getting-started/` (`try-it`, `local-dev`, `first-call`)
3. `docs/api/`
4. `docs/architecture.md` (call lifecycle as built; not the `architecture/` folder)
5. `docs/guides/`
6. `frontend/README.md`
7. Target design: `docs/brief.md`, `concept/`, `architecture/`, `components/`, `adr/`, `plan/`

## Repo map

| Path | What | Status |
|---|---|---|
| `levi/` | `server.py`, `director.py`, `lookup.py`, `show.py`, `voice.py`, `memory.py`, `config.py`, `sim.py`, `chat.py`, `notes.py`, `preflight.py` | Built |
| `personas/levi.yaml`, `personas/levi_general.yaml` | Levi's facts and lines, and his everyday talk. `load_kit()` loads both | Built |
| `tests/` | `test_engine.py` (+ `transcripts.yaml`), `test_gateway.py`, `test_show.py`, `test_lookup.py`, `test_storage.py`, `test_cli.py`, `test_chat.py`, `test_notes.py`, `test_loopback.py` | Built |
| `examples/` | `/state` reader, local benchmark | Built |
| `frontend/` | The Booth: `shared/`, `server/`, `web/`. Browser chat: `web/chat.html`, `web/src/chat/` | Built, loopback only |
| `docs/` | VitePress handbook | Mixed |
| `docs/proposed_architecture/` | Draft persona kit, schemas, 29 draft transcripts, old MkDocs files | Target, not loaded, excluded from the site |
| `Dockerfile`, `compose.yaml`, `.dockerignore` | The server in a container, memory in the `levi-data` volume | Built |
| `.github/workflows/` | `check.yml`, `booth.yml`, `docs.yml`, `container.yml` | Built |

## Commands

```sh
uv sync --locked
make check          # ruff, format check, pytest (387 tests)
make sim            # text simulator
cd frontend && npm run dev:chat   # chat in the browser, after npm ci
make dev            # gateway on 127.0.0.1:8080, one worker only
docker compose up   # the same gateway in a container
make docs-build     # fails on dead links
cd frontend && npm ci && npm run build && npm test && npm run test:loopback
uv run python -m levi.preflight
```

## Update together

| You changed | Also update |
|---|---|
| Route, frame or `/state` field | `docs/api/http.md`, `docs/api/websocket.md`, `frontend/shared/protocol.ts`, `docs/guides/frontend.md`, `tests/test_gateway.py` |
| Setting in `levi/config.py` | `.env.example`, `docs/api/config.md`, tests |
| Director rules, scenes, caps | `docs/api/modules.md`, `docs/architecture.md`, `docs/api/index.md`, `tests/transcripts.yaml`, `docs/guides/testing.md` |
| `personas/levi.yaml` | `tests/transcripts.yaml`, and `ABOUT` in `levi/notes.py` if an entry is added or renamed |
| A file or folder the server needs at runtime | `Dockerfile`, `.dockerignore` |
| Test count | `docs/guides/testing.md` (`uv run pytest --collect-only -q`) |
| `frontend/` | `frontend/README.md`, `docs/guides/frontend.md` |
| A target feature gets built | The ledger, its `components/` status line, its ADR "As built" note |
| A decision | New ADR (`docs/adr/000-template.md`) and a row in `docs/adr/index.md` |

Run `graphify update .` after code changes if `graphify-out/` exists.

## Writing rules

- State "built" or "target" up front on pages that could be mistaken for the other.
- Every number needs a command that reproduces it.
- Link docs with relative paths, never branch URLs. VitePress can't link outside `docs/`, so write those paths as code (`frontend/README.md`).
- No real lyrics, secrets, tokens or phone numbers.
- Admonitions use `!!!` (handled in `docs/.vitepress/markdown.ts`); tabs use `:::` code-group.
- Issue and PR drafts go in the git-ignored `tmp.md`.

## Where to look

| Need | Page | Notes |
|---|---|---|
| How a call runs (built) | `docs/architecture.md` | Voice path, scenes, memory, frontend contract, unverified items, planned extras |
| Run, test, local layout | `docs/getting-started/local-dev.md` | Setup, where things run, test ladder, docs checks |
| Something is wrong | `docs/robustness/runbook.md` | "Built today: symptom to fix" first, then the target taxonomy F1–F19 |
| First real call | `docs/getting-started/first-call.md` | Checklist only; failures link to the runbook |
| Deploy and roll back | `docs/guides/deployment.md` | Monitoring links to the runbook |

Retired: `architecture/live-call.md` (merged into `architecture.md`) and `architecture/local-topology.md` (merged into `local-dev.md`). Don't recreate them. Put new failure rows in the runbook, not in other pages.

## Page outline

Operational pages open with: title, a one-line **Built** or **Target** label, an "On this page" line of anchors, then sections. Keep failure tables, run steps and diagrams in one page each and link to them elsewhere.

## Conventions in the docs

- `docs/components/*`: a `> **Status: ...**` line under the title.
- `docs/architecture/*`: a "Target design" banner.
- `docs/adr/*`: an "As built" section. Status changes need a team decision.

Counts: 31 runnable scenarios (`tests/transcripts.yaml`), 29 draft transcripts (`docs/proposed_architecture/tests/transcripts/`), 387 pytest cases.

## Open documentation items

- Keep the M0 evidence in `docs/plan/milestones.md` current as the team verifies each result.
- ADR 001–006 are still Proposed.
- Delete the untracked `docs/proposed_architecture/docs/` and the old MkDocs files once the team agrees.
- Persona wording differs between the bible, the draft `persona.yaml` and `personas/levi.yaml`.
- No Booth page in the site; `frontend/README.md` is outside it.

## Safety boundaries

Don't weaken these without team review.

- Adults only. Under-18 disclosures get a scripted sign-off; self-harm phrases get the fixed response in `levi/director.py`.
- Memory is opt-in: saved only after a spoken "yes", keyed by `HMAC(MEMORY_SECRET, phone)`. No phone numbers or transcripts stored.
- `/state` is read-only and covers all calls. Never expose it to a browser; `STATE_TOKEN` stays on the server.
- Levi never claims to be human. Model output passes `allowed()` before it is spoken.
