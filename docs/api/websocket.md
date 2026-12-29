# WebSocket protocol

**Built** (real-call Twilio leg untested locally). Source: `levi/server.py`. There are two sockets:

- [`/ws`](#ws-ws-the-call) carries one call between Twilio Conversation Relay and Levi.
- [`/state`](#ws-state-the-dashboard-feed) sends read-only call status to a trusted server.

**On this page:** [Current status](#current-status) · [`WS /ws`](#ws-ws-the-call) · [`WS /state`](#ws-state-the-dashboard-feed) · [Call state lifecycle](#call-state-lifecycle)

All messages are JSON.

## Current status

This diagram shows the call and dashboard path **as the code runs today**. `Call.state` (what the
line is doing, in `levi/server.py`) and `Session.scene` (where the conversation is, in
`levi/director.py`) change independently and are combined into each `agent.state` frame on `/state`.

```mermaid
flowchart LR
  twilio["Twilio ConversationRelay<br/>[built, untested on a real call]"]
  voice["POST /voice<br/>admit call, return TwiML and ticket<br/>[built, untested on a real call]"]
  voice_after["POST /voice/after<br/>signed hangup callback, return Hangup<br/>[built, untested on a real call]"]
  ws["WS /ws<br/>setup, prompt, interrupt,<br/>dtmf, error, speaker-events<br/>[built, untested on a real call]"]

  subgraph gateway["Levi gateway (levi/server.py + levi/director.py)"]
    direction TB
    cstate["Call.state<br/>admitted, thinking, sent, speaking,<br/>listening, disconnected, resumed, ended<br/>[built]"]
    scene["Session.scene<br/>OPEN, CHECK_IN, FOLLOW_UP,<br/>HANG, WIND_DOWN, END<br/>[built]"]
    planned_scenes["Planned scenes:<br/>HOOK, REPLAY, TRACK<br/>[not built]"]
    scene -.-> planned_scenes
  end

  state_ws["WS /state<br/>read-only bearer feed,<br/>snapshot + agent.state (32-item queue)<br/>[built]"]
  booth_srv["The Booth server (frontend/server/)<br/>trusted loopback BFF + SSE /events<br/>[built]"]
  browser["Browser (frontend/web/)<br/>private loopback operator view<br/>[built]"]
  public_auth["Public per-viewer auth and<br/>per-call binding<br/>[not built]"]

  twilio -->|signed webhook| voice
  voice -->|ConversationRelay TwiML + ticket| twilio
  voice -->|admitted / 30 s expire| cstate
  twilio -->|signed hangup callback| voice_after
  voice_after -->|Hangup TwiML| twilio
  voice_after -->|discard hangup| cstate
  twilio <-->|signed wss + text/end| ws
  ws --> cstate
  ws --> scene
  cstate -->|publish / discard| state_ws
  scene -->|current scene| state_ws
  booth_srv -->|Authorization: Bearer STATE_TOKEN| state_ws
  state_ws -->|snapshot + agent.state| booth_srv
  booth_srv -->|SSE /events| browser
  booth_srv -.-> public_auth
```

- **Built:** runs locally and is covered by automated tests (`tests/test_gateway.py`, `tests/test_engine.py`, `frontend/` unit and loopback tests).
- **Built, untested on a real call:** implemented and rehearsed with signed local requests, but live Twilio audio, speaker events, barge-in and keypad `0` still need a real phone check (see [Built today vs target](index.md#built-today-vs-target) and [First real call](../getting-started/first-call.md)).
- **Not built:** planned scenes (`HOOK`, `REPLAY`, `TRACK`) and authenticated per-viewer call isolation for public browsers.

## `WS /ws`: the call

### Connecting

The server refuses the connection with HTTP `403` unless:

- `KILL_SWITCH=false`,
- the URL has no query string, and
- `X-Twilio-Signature` matches the public `/ws` address. Both `wss://` and `https://` forms
  are accepted, with or without a trailing slash.

The first message must arrive within 5 seconds:

```json
{
  "type": "setup",
  "callSid": "CA…",
  "customParameters": { "ticket": "RANDOM-TICKET" }
}
```

The server closes the socket with code `1008` if the message is late or invalid, the call is
unknown or already connected, or the ticket is wrong. A call that has connected before must
also send `"connectionType": "reconnect"`.

### Messages from Twilio

| `type` | Fields used | What the server does |
|---|---|---|
| `prompt` | `voicePrompt`, `last` | Replies once `last` is `true`. Partial prompts are ignored. Text is cut to 600 characters. |
| `interrupt` | `utteranceUntilInterrupt` | Stops the current reply, keeps only what the caller heard, and cancels any unanswered save question. |
| `dtmf` | `digit` | `0` ends the call with a sign-off. Other digits are ignored. |
| `error` | None | Cancels pending consent. One recovery reply is allowed. A second error without a new caller turn ends the relay. |
| `info` | `name`, `value` | Boolean `agentSpeaking` notifications update playback state. `clientSpeaking` pauses the silence and wind-down timers until the caller stops, for up to 60 seconds without another speaker event. Speaker activity resets the silence timer. |

Other types are ignored. Invalid JSON, or a final `prompt` whose `voicePrompt` is not a
string, closes the socket with `1008`. During sign-off the server still processes playback notifications but ignores new prompts and interruptions.

### Messages to Twilio

**`text`** carries one sentence. The last part of a reply has `"last": true`.

```json
{ "type": "text", "token": "Hey, Sam.", "last": false, "interruptible": true }
{ "type": "text", "token": " What's the big thing coming up for you?", "last": true, "interruptible": true }
```

The sign-off is sent with `"interruptible": false`.

**`end`** follows the sign-off playback start and stop notifications. If playback is never reported, the server waits 6 seconds. If it starts but never stops, the server waits up to 12 seconds more. Verify both by ear on the first live call.

```json
{ "type": "end", "handoffData": "{\"reason\": \"signoff\"}" }
```

### When a "yes" counts

A save is accepted only after the whole question has been played, meaning `agentSpeaking` went to
`true` and back to `false`. If this connection has reported no speaker events at all, the answer
must arrive at least 2 seconds after the question was sent. An earlier "yes" saves nothing.

### Timers

| After | What happens | Setting |
|---|---|---|
| 15 s of silence | Levi checks the caller is there | Fixed |
| 15 s more | Sign-off | Fixed |
| 240 s in the call | Levi starts to wind down | `CALL_SOFT_CAP_SECONDS` |
| 300 s in the call | Sign-off, even in the middle of a reply | `CALL_HARD_CAP_SECONDS` |

The server checks these about once a second.

### Reconnect window

If the socket drops, pending consent is cleared and the call is kept for 12 seconds. Reconnecting in that time resumes it:

| When the socket dropped | What Levi says |
|---|---|
| During the sign-off | The sign-off again |
| Before he answered a caller turn meant for the model | The `recovery` line from `personas/levi.yaml` (currently `"Sorry, Blue was barking. Can you say that again?"`) |
| Any other time | Nothing; he waits for the caller |

After 12 seconds the call ends. Restarting the server also ends every call.

## `WS /state`: the dashboard feed

Connect from a server you trust, never from a browser, because the token must stay secret:

```http
Authorization: Bearer <STATE_TOKEN>
```

A wrong token, or an empty `STATE_TOKEN` setting, is refused with HTTP `403`.

The first message lists the calls that have connected. Updates follow, one at a time:

```json
{ "type": "snapshot", "seq": 13, "calls": [{ "type": "agent.state", "id": "6fd276fb973abe22", "scene": "CHECK_IN", "state": "sent" }] }
{ "type": "agent.state", "seq": 14, "id": "6fd276fb973abe22", "scene": "HANG", "state": "thinking" }
{ "type": "agent.state", "seq": 15, "id": "6fd276fb973abe22", "scene": "END", "state": "ended", "reason": "signoff" }
```

| Field | Meaning |
|---|---|
| `seq` | Monotonic server-wide sequence number starting at `0`. Captured synchronously on `snapshot` at observer registration and incremented by `1` on each published `agent.state` frame (omitted inside `snapshot.calls` items). |
| `id` | A random ID for the call, unrelated to Twilio's |
| `scene` | `OPEN`, `CHECK_IN`, `FOLLOW_UP`, `HANG`, `WIND_DOWN` or `END` |
| `state` | See below |
| `reason` | Included only when `state` is `ended`: `signoff`, `hangup`, `expired` or `relay_error` |

| `state` | Meaning |
|---|---|
| `admitted` | The signed `/voice` request was accepted. This is the initial internal state; unopened calls are excluded from `/state` snapshots and `admitted` is never published explicitly. If the call expires (30 s) or receives `/voice/after` before `/ws` `setup`, `discard()` still publishes `ended`. |
| `thinking` | Levi is preparing a reply |
| `sent` | The reply was handed to Twilio. It may still be playing. |
| `speaking` | The relay reported agent playback started |
| `listening` | The caller interrupted or playback stopped |
| `disconnected` | The socket dropped and the call may resume |
| `resumed` | The call reconnected |
| `ended` | The call is over, so remove it. Includes `reason` (`signoff`, `hangup`, `expired` or `relay_error`). |

- The feed is one-way. Sending anything closes the socket with `1008`.
- A slow client loses its oldest updates after 32 are waiting. Track `lastSeq` from `snapshot.seq`: if an `agent.state` arrives with `seq > lastSeq + 1`, `seq - lastSeq - 1` updates were dropped—close the socket, ignore any late frames from it, and reconnect for a fresh snapshot.
- The feed never includes phone numbers, transcripts, tickets or Twilio IDs.

### Call state lifecycle

`Call.state` starts in `admitted` when `POST /voice` accepts a call (excluded from `/state`
snapshots until `/ws` `setup` opens the call), then moves through the primary lifecycle paths
below until `discard()` publishes `ended`. The diagram summarizes the main paths in
`levi/server.py` rather than every async interleaving (for example, a new final prompt, `dtmf 0`,
first error or hard cap arriving during `thinking` cancels the in-flight reply and publishes
`thinking` again).

```mermaid
stateDiagram-v2
  [*] --> admitted: POST /voice
  admitted --> thinking: /ws setup opens call
  admitted --> ended: 30 s timeout (expired) or /voice/after (hangup)

  thinking --> sent: text sent to relay
  thinking --> listening: interrupt
  sent --> speaking: agentSpeaking=true
  sent --> listening: interrupt
  sent --> thinking: final prompt, dtmf 0, first error or timer
  speaking --> listening: agentSpeaking=false or interrupt
  speaking --> thinking: final prompt, dtmf 0, first error or timer
  listening --> thinking: final prompt, dtmf 0, first error or timer

  note right of speaking
    agentSpeaking=true is accepted from any connected state
    (thinking, listening, resumed -> speaking);
    if an in-flight speak() finishes afterward, it publishes sent (speaking -> sent).
  end note

  thinking --> disconnected: /ws drops
  sent --> disconnected: /ws drops
  speaking --> disconnected: /ws drops
  listening --> disconnected: /ws drops
  disconnected --> resumed: reconnect within 12 s
  resumed --> thinking: recovery, sign-off, final prompt, dtmf 0, first error or timer
  resumed --> listening: interrupt
  resumed --> disconnected: /ws drops again

  listening --> ended: sign-off playback completed (signoff)
  sent --> ended: 6 s without playback (signoff)
  speaking --> ended: playback never stops, 12 s more (signoff)
  disconnected --> ended: 12 s timeout (expired) or /voice/after (hangup)
  ended --> [*]

  note right of ended
    Any connected state can also move to ended on:
    POST /voice/after (hangup) or
    a 2nd error before a new final prompt (relay_error, when scene != END).
  end note
```

| `ended` `reason` | When it is emitted |
|---|---|
| `signoff` | Levi finishes the sign-off reply and sends `end` to Twilio |
| `hangup` | Twilio sends the signed `POST /voice/after` callback while the call is still tracked |
| `expired` | `expire()` drops an unopened admitted call after 30 s or a `disconnected` call after 12 s |
| `relay_error` | A second relay error occurs on the same connection before a new final caller prompt (`last=true`) is processed |

See the [frontend contract](../architecture.md#frontend-contract) and the [runnable dashboard reader](../guides/frontend.md) for how to use the feed safely.
