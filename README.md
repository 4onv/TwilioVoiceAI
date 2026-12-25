# Levi

Levi is a virtual pop singer who asks an adult caller for permission to remember an upcoming event. Call back after the audition and he asks how it went.

**[Watch the simulator demo](https://4onv.github.io/TwilioVoiceAI/getting-started/try-it#watch-the-demo)** · [Try it in five minutes](docs/getting-started/try-it.md) · [See what works today](docs/api/index.md#built-today-vs-target)

The video shows actual scripted text from the local simulator. For a private view of call events, run [The Booth](frontend/README.md).

![Voice call path from Twilio to the FastAPI gateway and Python director](docs/architecture.svg)

**Prototype status** — The Python simulator and FastAPI relay run locally. The default uses scripted replies. There is an optional Gemini adapter for unscripted dialogue. A real Twilio phone call, live model quality and end-to-end latency still need verification. Music generation is deferred.

[Team handbook](https://4onv.github.io/TwilioVoiceAI/) · [First phone call checklist](docs/getting-started/first-call.md)

[Backend development](docs/guides/backend.md) · [Testing](docs/guides/testing.md) · [Deployment](docs/guides/deployment.md) · [Frontend integration](docs/guides/frontend.md) · [Performance](docs/guides/performance.md)

## Try both calls in a minute

Install [uv](https://docs.astral.sh/uv/) and run these commands from the checkout. No account, model key or phone number is needed.

```sh
uv sync --locked
uv run python -m levi.sim --caller sam --db :memory:
```

Enter one line at a time.

```text
Call me Sam.
My audition is tomorrow.
Yes, please.
/call
It went badly.
Forget me.
/call
/quit
```

The second call should begin with Sam’s audition. The third should have a fresh greeting. Try “I got the part!” in a new run. Refuse the save request and redial to check that nothing carried over. Omit `--db :memory:` to keep synthetic profiles across launches in `simulation.sqlite`.

## Rescue Levi's open mic

Run the simulator again. Type **Start the show**. Levi's mic dies and the audience starts leaving. Choose **inside** or **outside**, then choose who gets the camera or how to win back the room. Ask **Who’s Sara?** or **What are my options?** along the way.

Try **Go back** before saving. Once you approve an ending, type `/call` and ask **What happened next?** The four endings have different follow-ups. **What did you save?** lists saved categories. **Forget the show** removes just the ending. **Forget me** clears both the ending and the caller profile.

## Verify the backend

```sh
uv run ruff check
uv run ruff format --check
uv run pytest -q
uv run uvicorn levi.server:create_app --factory --host 127.0.0.1 --port 8080 --workers 1 --ws websockets-sansio
```

The last command serves [health status](http://127.0.0.1:8080/health). On systems with Make, use `make check`, `make sim`, `make sim-suite` and `make dev`. The test suite includes a real loopback HTTP and WebSocket server with a simulated Twilio client. No tunnel is opened.

With Docker, `docker compose up` starts the same server without uv. See [Run with Docker Compose](docs/guides/deployment.md#run-with-docker-compose).

## Documentation site

The team handbook (architecture, character, ADRs) and the [existing API reference](docs/api/index.md) live in [`docs/`](docs/index.md) as a VitePress site:

```sh
cd docs && npm ci   # needs Node.js 18+
npm run dev      # http://127.0.0.1:5173
npm run build    # fails on links to missing pages
```

Or, once installed, `make docs` / `make docs-build` from the repository root. Most handbook pages describe the target design; [Built today vs target](docs/api/index.md#built-today-vs-target) lists what the prototype does now.

## Connect a shared development number

Use the [first phone call checklist](docs/getting-started/first-call.md). Run `uv run python -m levi.preflight` to check local settings. The optional `--public` check exercises a trusted team endpoint using a synthetic caller. `--model` makes one separate Gemini request and may cost credit. Only a live phone test verifies the number, audio and interruption timing.

## Work on one part

- **Character** — Edit [Levi’s starter lines](personas/levi.yaml) and [dialogue cases](tests/transcripts.yaml). The biography and wording are provisional. The first review needs a career detail, daily habit, personality trait, two greetings and one recovery line.
- **Backend** — See the [call lifecycle and trade-offs](docs/architecture.md), [director](levi/director.py) and [provider](levi/voice.py).
- **Frontend** — [The Booth](frontend/README.md) is the local, loopback-only dashboard for the read-only [`/state` stream](docs/architecture.md#frontend-contract). To build your own viewer, see [frontend integration](docs/guides/frontend.md). The public browser should never receive the shared secret.

Before submission, confirm the team’s open-source license, live judge access and the other [Devpost requirements](https://twilio.devpost.com/).
