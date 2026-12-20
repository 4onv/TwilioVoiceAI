# Levi

An adult caller tells a virtual pop artist about tomorrow’s audition. With permission, Levi remembers it. When the caller rings back, he asks how it went.

![Voice call path from Twilio to the FastAPI gateway and Python director](docs/architecture.svg)

**Prototype status** — The Python simulator and FastAPI relay run locally. The default uses scripted replies. There is an optional Gemini adapter for unscripted dialogue. A real Twilio phone call, live model quality and end-to-end latency still need verification. Music generation is deferred.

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

## Verify the backend

```sh
uv run ruff check
uv run ruff format --check
uv run pytest -q
uv run uvicorn levi.server:create_app --factory --host 127.0.0.1 --port 8080 --workers 1 --ws websockets-sansio
```

The last command serves [health status](http://127.0.0.1:8080/health). On systems with Make, use `make check`, `make sim`, `make sim-suite` and `make dev`. The test suite includes a real loopback HTTP and WebSocket server with a simulated Twilio client. No tunnel is opened.

## Documentation site

The team handbook (architecture, character, ADRs) and the [existing API reference](docs/api/index.md) live in [`docs/`](docs/index.md) as a VitePress site:

```sh
cd docs && npm ci   # needs Node.js 18+
npm run dev      # http://127.0.0.1:5173
npm run build    # fails on links to missing pages
```

Or, once installed, `make docs` / `make docs-build` from the repository root. Most handbook pages describe the target design; [Built today vs target](docs/api/index.md#built-today-vs-target) lists what the prototype does now.

## Connect a shared development number

1. Copy [the sample settings](.env.example) to a private `.env`. Keep all keys and databases out of Git. Use one worker behind a trusted HTTPS endpoint with WebSocket upgrade support. The server keeps active calls in memory.
2. Set `PUBLIC_BASE_URL` to the HTTPS origin without a trailing slash, `TWILIO_AUTH_TOKEN` to the account auth token and `MEMORY_SECRET` to a separate, random secret of at least 32 characters. Optionally set `TTS_VOICE` to a supported ElevenLabs voice ID. An empty voice uses Twilio’s defaults.
3. For **synthetic** live-model testing, set `LLM_PROFILE=dev`, `GEMINI_MODEL` and `GEMINI_API_KEY`. Try `uv run python -m levi.sim --live --db :memory:`. The server selects the model from the environment at startup. The CLI requires explicit `--live`. Both dev and demo currently use the same adapter. Review provider data handling and obtain caller consent before using real conversations.
4. With the number owner’s approval, set `KILL_SWITCH=false`, restart the server and point the number’s incoming voice webhook at `POST https://YOUR-HOST/voice`. Twilio services and model calls may incur charges. Use test numbers you control. Confirm the greeting, interrupt it, give consent, hang up, redial and erase the profile. Restore the kill switch and restart after the test.
5. Confirm `POST /voice/after` releases the call. In a separate run, drop the relay socket during a reply and verify the original call resumes. Check the last sign-off by ear. A passing simulator cannot establish audio quality.

## Work on one part

- **Character** — Edit [Levi’s starter lines](personas/levi.yaml) and [dialogue cases](tests/transcripts.yaml). The biography and wording are provisional. The first review needs a career detail, daily habit, personality trait, two greetings and one recovery line.
- **Backend** — See the [call lifecycle and trade-offs](docs/architecture.md), [director](levi/director.py) and [provider](levi/voice.py).
- **Frontend** — Connect a trusted server to the [read-only status stream](docs/architecture.md#frontend-contract). The public browser should never receive the shared secret.

Before submission, confirm the team’s open-source license, live judge access and the other [Devpost requirements](https://twilio.devpost.com/).
