# Configuration reference

Source: `Settings` in `levi/config.py`. Values come from environment variables, then from a
`.env` file in the directory you start the server from. Unknown names are ignored. Settings
are read once, so restart the server after a change.

```bash
cp .env.example .env
```

The defaults are safe for local work: voice is off and replies are scripted.

## Voice and Twilio

| Variable | Default | Purpose |
|---|---|---|
| `KILL_SWITCH` | `true` | `true` refuses all calls. Set `false` to take calls. |
| `PUBLIC_BASE_URL` | empty | The public `https://` address, without a path or trailing slash |
| `TWILIO_AUTH_TOKEN` | empty | **Secret.** Checks that requests come from Twilio |
| `TTS_VOICE` | empty | ElevenLabs voice ID. Empty uses Twilio's default voice. |

## Memory and dashboard

| Variable | Default | Purpose |
|---|---|---|
| `MEMORY_SECRET` | empty | **Secret.** Turns phone numbers into pseudonymous keys. Changing it disconnects every saved profile from its caller. |
| `DATABASE` | `levi.sqlite` | SQLite file for saved profiles. Docker Compose always uses `/data/levi.sqlite`. |
| `STATE_TOKEN` | empty | **Secret.** Token for [`/state`](websocket.md#ws-state-the-dashboard-feed). Empty turns the feed off. |

## Limits

| Variable | Default | Minimum | Purpose |
|---|---|---|---|
| `MAX_CALLS_PER_NUMBER_PER_DAY` | `6` | 1 | Calls allowed per caller each day |
| `MAX_CONCURRENT_CALLS` | `3` | 1 | Calls allowed at once |
| `CALL_SOFT_CAP_SECONDS` | `240` | 1 | When Levi starts to wind down |
| `CALL_HARD_CAP_SECONDS` | `300` | 2 | When Levi signs off |

## Live model

| Variable | Default | Purpose |
|---|---|---|
| `LLM_PROFILE` | `fake` | `fake` uses scripted replies. `dev` and `demo` both use Gemini. |
| `GEMINI_MODEL` | empty | Gemini model ID |
| `GEMINI_API_KEY` | empty | **Secret.** Gemini API key |

## Startup checks

The server will not start if a value has the wrong type or format, or if any of these apply:

| Problem | Fix |
|---|---|
| `KILL_SWITCH=false` without the settings calls need | Set `PUBLIC_BASE_URL`, `TWILIO_AUTH_TOKEN`, and a `MEMORY_SECRET` of at least 32 characters |
| `STATE_TOKEN` is shorter than 32 characters | Use a longer value, or leave it empty |
| `LLM_PROFILE` is `dev` or `demo` without Gemini settings | Set `GEMINI_MODEL` and `GEMINI_API_KEY` |
| The soft cap is not below the hard cap | Lower `CALL_SOFT_CAP_SECONDS` or raise `CALL_HARD_CAP_SECONDS` |

Create each secret separately:

```bash
openssl rand -hex 32
```

Git ignores `.env`. Never commit real keys or put them in `.env.example`.
