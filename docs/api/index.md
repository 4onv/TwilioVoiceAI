# Existing API

This section documents the prototype **as it runs today**. It is one FastAPI app, built by
`create_app()` in `levi/server.py`. Most other pages on this site describe the
[target design](#built-today-vs-target).

## Start the server

::: code-group

```bash [Make]
make dev
```

```bash [uvicorn]
uv run uvicorn levi.server:create_app --factory \
  --host 127.0.0.1 --port 8080 --workers 1 --ws websockets-sansio
```

:::

Check it from another terminal:

```bash
curl http://127.0.0.1:8080/health
# {"status":"ok","voice_enabled":false,"profile":"fake"}
```

Run **one worker only**. Active calls live in that process's memory, and a restart loses them.

## Routes

| Method | Path | Who calls it | Purpose | Protected by |
|---|---|---|---|---|
| `GET` | [`/health`](http.md#get-health) | Anyone | Shows whether voice is on | Nothing |
| `POST` | [`/voice`](http.md#post-voice) | Twilio | Answers an incoming call with TwiML | Twilio signature |
| `POST` | [`/voice/after`](http.md#post-voice-after) | Twilio | Ends the call and frees its slot | Twilio signature |
| `WS` | [`/ws`](websocket.md#ws-ws-the-call) | Twilio | Carries the conversation | Twilio signature and ticket |
| `WS` | [`/state`](websocket.md#ws-state-the-dashboard-feed) | Your dashboard server | Streams call status | Bearer token |

FastAPI's generated docs (`/docs`, `/redoc`, `/openapi.json`) are turned off, so this
section is the reference.

## How a call flows

```mermaid
sequenceDiagram
  participant T as Twilio
  participant S as Levi server
  T->>S: POST /voice (signed)
  S-->>T: TwiML with the /ws address and a ticket
  T->>S: WS /ws, then setup with the ticket
  S-->>T: text (greeting)
  loop Each turn
    T->>S: prompt
    S-->>T: text (reply)
  end
  S-->>T: text (sign-off), then end
  T->>S: POST /voice/after (signed)
  S-->>T: Hangup
```

The [call lifecycle](../architecture.md) explains each step and the memory rules.

## Authentication

1. **Twilio signature.** `X-Twilio-Signature` is checked with `TWILIO_AUTH_TOKEN` against the
   public URL. Any request with a query string is refused.
2. **Ticket.** `/voice` creates a random ticket for each call. The `setup` message on `/ws`
   must return it, including after a reconnect.
3. **Bearer token.** `/state` needs `Authorization: Bearer <STATE_TOKEN>`. Leaving
   `STATE_TOKEN` empty turns the feed off.

Tickets and bearer tokens are compared in constant time.

## Built today vs target

**Call status · December 24, 2026.** The signed gateway and opt-in memory work locally. A real phone call is still unverified. Run `uv run python -m tests.test_loopback` from the repository root for a private rehearsal with a temporary database. The [first-call checklist](../getting-started/first-call.md) covers what to listen for on an upgraded account.

| Evidence | Current result | What would settle it |
| --- | --- | --- |
| Phone greeting and interruption | Local messages pass. Audio untested. | An adult tester hears one greeting and can cut in without a stale reply. |
| Save, redial and forget | Simulated calls pass. Caller ID on the shared line is unverified. | Redial on the same phone after consent, then again after deletion. |
| Keypad exit | Local sign-off and end frame pass. Telephone keypad untested. | Press 0 and hear the entire goodbye before disconnect. |
| Hosting | Local Docker Compose with a persistent volume. Public host undecided. | Verify a restart with a saved test profile and a public HTTPS and WSS rehearsal. |

Next, confirm the shared line, account and spending limit privately. See [M0 evidence and scope](../plan/milestones.md#m0-evidence) for the outstanding team decisions.

| Area | Prototype (runs today) | Target design |
|---|---|---|
| Scenes | `OPEN`, `CHECK_IN`, `FOLLOW_UP`, `HANG`, `WIND_DOWN`, `END` | Adds `HOOK`, `REPLAY`, `TRACK` ([state machine](../architecture/state-machine.md)) |
| [Open mic](../getting-started/try-it.md#play-the-open-mic) | Two spoken choices, four endings, undo and an optional callback | New episodes and dated story beats |
| Memory | A first name and topic, plus a separately approved show ending | Facts, open loops, hooks, seen items ([memory](../architecture/memory.md)) |
| Persona | [Short stories](modules.md#character-dialogue) and random greetings in `personas/levi.yaml`, everyday talk in `personas/levi_general.yaml` | A folder-based [persona kit](../concept/persona-kit.md); a draft is in `docs/proposed_architecture/personas/` |
| Phrasing | Scripted lines, or Gemini when configured | Several providers with a backup model ([phrasing LLM](../components/phrasing-llm.md)) |
| Safety | Regex rules in the director, plus an output filter | Separate [boundary guard](../components/boundary-guard.md) with a classifier |
| Under-18 caller | Recognized age disclosures trigger an adults-only sign-off | Keep the same boundary and test more phrasings |
| Self-harm | A recognized phrase triggers a scripted response about immediate danger and reaching a trusted person | Keep the location-neutral response and review it with the team |
| Dashboard | [The Booth](../guides/frontend.md) shows simulated or local live state, including call-ending reasons | Authenticated, per-viewer access for public use |
| Silence | Nudge at 15 s, sign-off after 15 s more | Nudge, check, goodbye over 26 s |
| Call length | Wind-down at 240 s, sign-off at 300 s | 360 s and 480 s ([cost guard](../components/cost-guard.md)) |
| Closed or over limit | Busy signal (`<Reject>`) | In-character "studio's closed" message |
| Reconnect | 12-second window, memory only | 60 seconds, then rebuilt from stored data |
| Browser chat | [Type to Levi](../getting-started/try-it.md#chat-in-the-browser) on your own computer, with scripted replies or a small model in the browser | Not part of the phone design |
| Music, event log, browser call page, usage triggers | Not built | See [Components](../components/index.md) |

## In this section

- [HTTP endpoints](http.md): requests, responses, limits and a signed test request.
- [WebSocket protocol](websocket.md): every message on `/ws` and `/state`.
- [Configuration reference](config.md): environment variables and startup checks.
- [Modules & CLI](modules.md): the Python package, simulator and tests.
