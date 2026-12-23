# Levi call lifecycle

This page describes the prototype as it runs today. The [system overview](architecture/overview.md) covers the target design.

The core test is one follow-up that feels earned. One adult caller shares an upcoming event, chooses whether to be remembered and calls back. The second call is the proof. A separate caller must never hear the first caller’s name or event.

![Levi backend](architecture.svg)

## Voice path

| Step | Input | Behavior |
| --- | --- | --- |
| Admit | Signed form at `POST /voice` | Check the signature against the configured public URL. Apply the kill switch, six calls per caller per server day and three concurrent sessions by default. Return TwiML containing the secure relay URL and a random ticket. |
| Start | Signed `/ws` upgrade and `setup` | Match the ticket and call SID with an admitted call. The director sends the only greeting. This gives the director control over follow-up and avoids a second TwiML greeting. |
| Listen | `prompt` | Process final prompts once they have `last=true`. A partial prompt cannot save a name or trigger a model request. |
| Decide | Python director | Handle identity, safety, interruption, consent, scene and topic before choosing phrasing. A deterministic line covers critical transitions. |
| Phrase | Optional Gemini stream | Give the model a scene, constrained facts, goal and short call history. Buffer and screen the short response before returning text by clause. Use the local line after a timeout, bad response or rejected text. |
| Interrupt | `interrupt` | Cancel pending phrasing, keep only the heard prefix of the latest reply and clear any pending consent question. |
| Resume | A new relay connection for the same call | Keep the session for 12 seconds after a drop. Check the ticket again. If generation was cut short, ask the caller to repeat. Process restarts lose active sessions. |
| End | Goodbye, keypad 0, two silences or time limit | Send a brief sign-off, wait for reported playback completion (6 seconds for it to start, then up to 12 more) and send `end`. The signed `POST /voice/after` callback releases the slot and hangs up. |

## Conversation and memory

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

Global exits apply in every active scene. The server nudges after 15 seconds of silence and winds down at four minutes by default. The five-minute hard limit starts sign-off. These are prototype settings, not contest rules.

- **During a call** the server keeps a short history, selected topic, optional first name, scene, consent prompt and timers. The CLI and voice gateway share the director. The CLI has no audio, idle timers or socket recovery.
- **Across calls** the SQLite table holds only a keyed HMAC of the calling number, an optional first name and one approved topic label. The label comes from the topic list in the YAML. A new save replaces the old topic. Anonymous callers cannot save. The script asks for explicit confirmation before writing a profile. A response closes the topic, a deferral leaves it available and “forget me” deletes the profile. The database has no raw phone or transcript column.
- **Privacy limits** include shared numbers and caller-ID spoofing. Caller ID is a weak identifier. Restrict this demonstration to controlled test numbers. A live model may receive personal details in dialogue. Profile deletion affects local data only. Review retention, consent, stronger identity checks, log redaction and provider policies before public access.

## Frontend contract

A trusted frontend server connects to `wss://YOUR-HOST/state` with `Authorization: Bearer <STATE_TOKEN>`. Use a dedicated random value at least 32 characters long. An empty setting disables the feed. The consumer receives a snapshot and then updates keyed by a random per-call ID.

```json
{"type":"snapshot","calls":[]}
{"type":"agent.state","id":"6fd276fb973abe22","scene":"CHECK_IN","state":"thinking"}
{"type":"agent.state","id":"6fd276fb973abe22","scene":"HANG","state":"sent"}
```

Replace local state on each snapshot. Handle `thinking`, `sent`, `speaking`, `listening`, `disconnected`, `resumed` and `ended`. Remove an ended call. Reconnect for a fresh snapshot on transport failure. The feed is read-only and omits caller identity, transcripts, tickets and Twilio SIDs. A slow consumer may miss updates. The trusted server must isolate each viewer’s session before passing events to a browser. The state `sent` means text was handed to the relay. Playback timing needs a separate live check before animating speech.

## Prototype boundaries and next checks

1. **Voice quality** — Run two real calls, interrupt mid-sentence and verify the sign-off. Measure caller stop to first audible reply. The model adapter measures time to first model text separately. Buffering for output checks costs time.
2. **Character** — Have a human score the same prompts with different phrasings. The scripted path recognizes a small set of English phrases. The guards are heuristic and can miss paraphrases. A natural, sustained conversation is the main remaining demo risk.
3. **Memory** — Test a different number, refusal, an interrupted save question, failure to write, redial after restart and deletion. Active sessions and daily counters are local to one process. The admission limit cannot replace a provider budget cap.
4. **Music** — Keep generation off the critical path until voice and memory pass. A later director action could request a brief original hook asynchronously, attach the result to the current call, and use a short-lived playback URL. Audio storage, replay and generation are outside this version.

## Protocol references

The gateway uses Twilio’s [ConversationRelay TwiML](https://www.twilio.com/docs/voice/twiml/connect/conversationrelay), [WebSocket event reference](https://www.twilio.com/docs/voice/conversationrelay/websocket-messages) and [request validation guidance](https://www.twilio.com/docs/usage/security). The optional phrasing adapter uses [Gemini streaming generation](https://ai.google.dev/api/generate-content).
