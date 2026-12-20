# Run it locally (target: under 30 minutes)

**Why you should care:** if a new teammate needs a senior person to get set up, that senior person is blocked too. This page is the only setup guide. If a step here fails, fix this page in the same PR as the fix.

Steps 1–3 need no account, API key or phone number.

## 0. Prerequisites

- `git`, `make` and [`uv`](https://docs.astral.sh/uv/getting-started/installation/). Python must be **3.11+**; `uv` can install it for you.
- For the docs site: [Node.js](https://nodejs.org/) 18 or newer. CI uses 22.
- For a real call (step 6): an [ngrok](https://ngrok.com/) account with its CLI signed in, and access to the team's Twilio project. Ask Lane D to invite you. **Do not buy your own number.** We share one dev number to save credit.

!!! newhere "New here? What's ngrok?"
    Twilio lives on the internet; your laptop doesn't. ngrok gives your laptop a temporary public web address, so Twilio can reach the server running on it.

## 1. Clone and install

```bash
git clone <repo-url> levi && cd levi
uv sync --locked           # creates .venv with app + dev dependencies
```

## 2. Talk to Levi in text, for free

```bash
uv run python -m levi.sim --caller sam --db :memory:
```

Tell him your name and that you have an audition tomorrow, then say yes when he asks to save it. Type `/call` to redial: he should ask how the audition went. `/quit` exits.

`make sim CALLER=sam` does the same but keeps profiles in `simulation.sqlite` between runs. Use made-up names and stories.

## 3. Run the checks

```bash
make check                 # lint, formatting and the full test suite
make sim-suite             # only the conversation tests
```

Run `make check` before every push.

## 4. Preview the docs

```bash
npm --prefix docs ci       # first time only
make docs                  # open http://127.0.0.1:5173
make docs-build            # production build; fails on links to missing pages
```

## 5. Check the draft persona kit (optional)

The [persona kit](../concept/persona-kit.md) and its [regression transcripts](../feedback/regression-suite.md) are drafts. The prototype does not load them yet, but you can validate them:

```bash
cd docs/proposed_architecture
uv run --no-project --with pyyaml --with jsonschema python scripts/kit_check.py
uv run --no-project --with pyyaml python scripts/transcripts_check.py
cd ../..
```

## 6. Place a real call

!!! warning "This costs credit and changes the shared number"
    Calls are charged to the team's Twilio balance. Check with Lane D before changing the dev number's webhook.

1. Start a tunnel in its own terminal and copy the `https://` address it prints:

    ```bash
    ngrok http 8080
    ```

2. Run `cp .env.example .env` and set these values:

    | Variable | Value |
    |---|---|
    | `PUBLIC_BASE_URL` | The ngrok address, with no trailing slash |
    | `TWILIO_AUTH_TOKEN` | From the team vault |
    | `MEMORY_SECRET` | A random value of 32+ characters, for example from `openssl rand -hex 32` |
    | `KILL_SWITCH` | `false` |

3. Start the server with `make dev`, then open `<ngrok address>/health`. It should show `"voice_enabled": true`.
4. In the Twilio Console, set the dev number's incoming voice webhook to `POST <ngrok address>/voice`.
5. Call the number and check that:

    - [ ] Levi greets you.
    - [ ] Talking over him stops his voice (barge-in).
    - [ ] If you let him save your event and call back, he asks about it.
    - [ ] "Forget me" clears it.

6. Set `KILL_SWITCH=true` and restart the server when you finish.

Replies are scripted by default. To try the live model, set `LLM_PROFILE=dev`, `GEMINI_MODEL` and `GEMINI_API_KEY`; add `--live` to the command in step 2 to use it in text. All settings are in the [configuration reference](../api/config.md).

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| Server won't start: "Voice requires a public HTTPS origin…" | `KILL_SWITCH=false` with a missing or short value | Set `PUBLIC_BASE_URL`, `TWILIO_AUTH_TOKEN` and a 32+ character `MEMORY_SECRET` |
| Call says "application error" immediately | The webhook points at an old ngrok address | Update the webhook and `PUBLIC_BASE_URL`, then restart |
| 403 on `/voice` | Signature checked against the wrong URL or token | Make `PUBLIC_BASE_URL` match the ngrok address exactly, and check the auth token |
| Busy signal | `KILL_SWITCH=true`, the daily limit (6 calls per number) or 3 calls already active | Check `/health`, then the limits in `.env` |
| Call connects, then silence | `/ws` refused or failed | Read the server output, and confirm the tunnel still runs |
