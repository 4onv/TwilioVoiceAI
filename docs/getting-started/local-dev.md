# Run it locally

**Built.** Steps 1–4 need no account, API key or phone. If a step fails, fix this page in the same PR as the fix.

**On this page:** [Setup](#setup) · [Where things run](#where-things-run) · [Test ladder](#test-ladder) · [Docs and kit checks](#docs-and-kit-checks) · [Real call](#real-call)

## Setup

Needs `git`, `make`, [`uv`](https://docs.astral.sh/uv/getting-started/installation/) (Python 3.11+, uv can install it) and Node 22 for the docs and The Booth.

```bash
git clone https://github.com/4onv/TwilioVoiceAI.git levi && cd levi
uv sync --locked                                   # app + dev dependencies
uv run python -m levi.sim --caller sam --db :memory:   # talk to Levi in text
make check                                         # ruff, format check, all tests
```

In the simulator: give a name and "I have an audition tomorrow", say yes to the save question, `/call` to redial (he asks about the audition), `/quit` to exit. `make sim CALLER=sam` keeps profiles in `simulation.sqlite`. Use made-up names. Run `make check` before every push.

## Where things run

```mermaid
flowchart LR
  subgraph Laptop
    sim[Simulator<br/>text only]
    app[FastAPI :8080<br/>/voice /ws /state]
    db[(SQLite +<br/>personas/levi.yaml)]
    booth[The Booth<br/>:5173]
    sim --> app
    app --> db
    app -->|/state| booth
  end
  app <-->|webhook + wss| tunnel[Tunnel] <--> cr[Twilio<br/>Conversation Relay]
  phone([Phone]) --> cr
  app -.optional.-> llm[Gemini]
```

- The simulator and the server share one director. Neither needs Twilio.
- Twilio can't reach your laptop, so a real call needs an HTTPS tunnel (`ngrok http 8080 --inspect=false`) or a team host.
- `make dev` runs the server on `127.0.0.1:8080`. Run **one** worker only.
- `docker compose up` runs the same server in a container, on the same port. Stop one before starting the other. See [Run with Docker Compose](../guides/deployment.md#run-with-docker-compose).

## Test ladder

Climb only when the rung below passes. Hang up when the thing you were checking works.

| Rung | Checks | Run | Cost |
|---|---|---|---|
| 1. Tests | Director, memory, gateway, storage | `make check` | $0 |
| 2. Simulator | Dialogue, consent, memory, forget-me | `make sim`, `make sim-suite` | $0 |
| 3. Loopback | Signed HTTP and WebSocket against a local server | included in `make check`; `uv run python -m levi.preflight --public` against your own host | $0 |
| 4. Real call | Audio, interruption timing, sign-off | [First phone call](first-call.md) | Twilio credit |

Only rung 4 tests sound and timing.

## Docs and kit checks

```bash
npm --prefix docs ci && make docs        # http://127.0.0.1:5173
make docs-build                          # fails on dead links
cd frontend && npm ci && npm run dev     # The Booth, same port: stop the docs first
npm run dev:chat                         # browser chat, from frontend/, same port
```

The draft persona kit is not loaded by the code but can be validated:

```bash
cd docs/proposed_architecture
uv run --no-project --with pyyaml --with jsonschema python scripts/kit_check.py
uv run --no-project --with pyyaml python scripts/transcripts_check.py
```

## Real call

Follow [First phone call](first-call.md). Use the team's shared number; don't buy your own. Ask the account owner for access. If the tunnel address changes, update both `PUBLIC_BASE_URL` and the number's voice webhook. The signature is checked against the public URL, never `localhost`.

Anything that goes wrong: [runbook, "Built today: symptom to fix"](../robustness/runbook.md#built-today-symptom-to-fix).
