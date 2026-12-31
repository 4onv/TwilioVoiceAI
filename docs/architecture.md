# Call lifecycle

**Built.** How a call runs in the prototype today. The planned design is in the [system overview](architecture/overview.md).

![Levi backend](architecture.svg)

**On this page:** [Voice path](#voice-path) · [Scenes](#scenes) · [Memory](#memory) · [Frontend contract](#frontend-contract) · [Not verified yet](#not-verified-yet) · [Planned, not built](#planned-not-built)

The test of the design: one caller shares an upcoming event, opts in, calls back, and Levi asks about it. A different caller must never hear it.

## Voice path

| Step | Trigger | What happens |
| --- | --- | --- |
| Admit | `POST /voice` (signed) | Check the signature against `PUBLIC_BASE_URL`. Apply the kill switch, 6 calls per number per day and 3 concurrent calls. Return TwiML with the `/ws` URL and a random ticket. |
| Start | `/ws` upgrade, `setup` | Match the ticket to the admitted call. The director sends the only greeting. |
| Listen | `prompt` | Act only on `last=true`. A partial prompt never saves a name or calls the model. |
| Decide | Director | Identity, safety, consent, scene and topic are decided in code before any phrasing. |
| Phrase | Gemini (optional) | Buffer and check the whole reply, then send it. On timeout (2.5 s), bad output or rejection, send the director's own line. |
| Interrupt | `interrupt` | Cancel phrasing, keep only the heard part of the last reply, drop any pending save question. |
| Resume | New `/ws` for the same call | Session survives 12 s, ticket checked again. A restart loses active sessions. |
| End | Goodbye, keypad 0, two silences or time cap | Send the sign-off, wait for playback to finish (6 s for it to start, then up to 12 s more), send `end`. `POST /voice/after` frees the slot. |

Wire details: [HTTP](api/http.md) and [WebSocket](api/websocket.md).

## Scenes

A story stays within the current scene. Asking about Blue during a follow-up leaves the saved event open. An interruption, a reconnect, a relay error or the silence timer clears the invitation. A new call starts with no story in progress.

```mermaid
stateDiagram-v2
    [*] --> OPEN
    OPEN --> CHECK_IN: new caller
    OPEN --> FOLLOW_UP: saved topic
    OPEN --> HANG: saved name only
    CHECK_IN --> HANG: name, topic or skip
    FOLLOW_UP --> HANG: answer or defer
    HANG --> WIND_DOWN: soft cap
    WIND_DOWN --> END: goodbye or hard cap
    HANG --> END: goodbye
    END --> [*]
```

Global exits (goodbye, forget me, safety) work in every scene. Defaults: nudge after 15 s of silence, wind down at 240 s, sign off at 300 s. These are prototype settings, not contest rules.

## Memory

- **In a call:** short history, scene, optional first name, topic, pending save question and timers. The simulator and the gateway share one director. The simulator has no audio, timers or reconnects.
- **Across calls:** the SQLite profile contains `HMAC(MEMORY_SECRET, number)`, optional first name, one approved topic. Saved only after a spoken "yes". A new save replaces the old topic. Answering closes it, deferring keeps it, "forget me" deletes both records. No phone number or transcript is stored. Anonymous callers cannot save.
- **Open mic:** the current decision stays in the session. Levi clarifies an ambiguous answer once. An answer may have filler around it, but any word that isn't part of an answer makes it a change of subject, which goes straight to ordinary dialogue on the same turn. Wind-down clears an open choice. Only a separate yes after the full save question stores an ending ID in `shows`. The same playback check protects both kinds of consent. An interrupted or stale yes cannot save an ending or retire a personal follow-up.
- **Everyday talk:** `levi/lookup.py` matches greetings, thanks, jokes and similar talk to a written reply. It runs after the safety and memory rules.
- **Limits:** caller ID is a weak identifier and can be spoofed or shared. A live model may see personal details. Keep this to controlled test numbers until retention, consent, log redaction and provider policies are reviewed.

## Frontend contract

A trusted server connects to `wss://HOST/state` with `Authorization: Bearer <STATE_TOKEN>` (32+ characters; empty disables the feed). It gets a snapshot, then `agent.state` updates keyed by a random per-call ID. The feed is read-only and omits caller identity, transcripts, tickets and Twilio SIDs. `sent` means text reached the relay, not that the caller heard it. The trusted server must isolate each viewer before anything reaches a browser. Frames: [WebSocket reference](api/websocket.md). Build a viewer: [frontend integration](guides/frontend.md).

## Not verified yet

1. **Voice quality and timing.** Needs real calls: interrupt mid-sentence, check the sign-off, measure caller-stops to first sound. See [first call](getting-started/first-call.md).
2. **Character.** Scripted rules match a small set of English phrases and can miss paraphrases. A sustained natural conversation is the main demo risk.
3. **Memory edge cases.** Different number, refusal, interrupted save, write failure, restart, deletion. Counters and sessions are per process, and the admission limit is not a spending cap.

## Planned, not built

The rest of the design is in [overview](architecture/overview.md), [state machine](architecture/state-machine.md) and [memory](architecture/memory.md). Extra detail from the retired live-call page (its sequence diagrams are in git history):

| Idea | Detail |
|---|---|
| Personalised opener | The webhook picks the opener before any model call. Needs a check that `welcomeGreeting` supports it; fallback is the first `text` after `setup`. |
| Latency budget | Our side ≤ 900 ms p50 and ≤ 1.5 s p95 to first audio: director and guard ≤ 50 ms, first model token ≤ 700 ms, first sentence flushed ≤ 150 ms later. |
| Hooks and tracks | `HOOK`, `REPLAY` and `TRACK` scenes. A hook is written, validated, saved, then performed. A produced track is generated asynchronously with wait lines and a 45 s timeout. |
| Model tool calls | The model may propose `remember`, `open_loop`, `close_loop`, `write_hook`, `replay`, `request_track`, `set_vibe`, `end_call`. The director decides each one. |

Sources: [ConversationRelay TwiML](https://www.twilio.com/docs/voice/twiml/connect/conversationrelay), [WebSocket messages](https://www.twilio.com/docs/voice/conversationrelay/websocket-messages), [request validation](https://www.twilio.com/docs/usage/security), [Gemini streaming](https://ai.google.dev/api/generate-content).
