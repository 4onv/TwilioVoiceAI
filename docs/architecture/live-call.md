# A live call, step by step

**Why you should care:** "latency" and "interruptions" are two of the things judges score under Technological Implementation ([rules](https://twilio.devpost.com/rules)). This page shows exactly where time is spent and what happens when the caller talks over Levi.

!!! newhere "New here? Three terms"
    - **TwiML:** a small XML document our server returns to tell Twilio what to do with a call. Ours says "connect this call to Conversation Relay at this WebSocket URL."
    - **WebSocket:** a phone line between two programs: one connection, messages both ways, open for the whole call.
    - **Barge-in:** the caller starts talking while Levi is talking. Conversation Relay stops his voice and tells us with an `interrupt` message.

## The happy path, in two parts

### Part 1: pickup and opener

```mermaid
sequenceDiagram
  autonumber
  actor C as Caller
  participant T as Twilio + CR
  participant W as /voice webhook
  participant M as Caller memory
  participant G as Gateway
  participant D as Director
  C->>T: dials number
  T->>W: POST /voice (signed)
  W->>W: check signature, rate limit, kill switch
  W->>M: peek profile by hashed number
  W-->>T: TwiML with personalised opener
  T-->>C: opener in Levi's voice
  T->>G: WebSocket open + setup
  G->>M: load full profile
  G->>D: start(session)
  Note over T,G: Fallback if welcomeGreeting can't carry the opener:<br/>send it as the first text message after setup
```

The caller hears Levi at step 6, **before** any LLM call. The opener comes from the variety engine (new, returning, or lapsed).

### Part 2: a turn that becomes a hook

```mermaid
sequenceDiagram
  autonumber
  actor C as Caller
  participant T as Twilio + CR
  participant G as Gateway
  participant D as Director
  participant M as Caller memory
  participant V as Levi's voice<br/>(core + LLM)
  participant H as Hook writer
  C->>T: "sing me something about that"
  T->>G: prompt (last=true)
  G->>D: on_caller_turn(text)
  D->>D: guard pre-check, intent, scene=HOOK
  D->>H: write_hook(story, genre)
  H->>V: constrained lyric request
  V-->>H: 4 lines
  H->>H: validate (original, length, rhyme)
  H-->>D: hook OK
  D->>M: save hook + memory write
  D->>V: stage direction: perform it
  V-->>G: "[singing softly] Clocked out at midnight…"
  G-->>T: streamed text tokens
  T-->>C: Levi sings the hook
  D->>M: mark moment_delivered
```

"Levi's voice" is the [character core](../components/character-core.md) building the stage direction plus the [phrasing LLM](../components/phrasing-llm.md) speaking it. They're drawn as one box here to keep the diagram readable.

!!! warning "Assumption: personalised `welcomeGreeting`"
    We plan to have the webhook pick the opener (new, returning, or lapsed, from the variety engine) and put it in the `welcomeGreeting` attribute, so Levi speaks with zero LLM latency at pickup. Lane D verifies the attribute name and whether it supports ElevenLabs audio tags against the [`<ConversationRelay>` noun reference](https://www.twilio.com/docs/voice/twiml/connect/conversationrelay) in week 1. Fallback: send the opener as the first `text` message right after `setup`.

**Latency budget** (target time-to-first-audio after the caller stops speaking):

| Step | Budget | Note |
|---|---|---|
| CR end-of-turn detection | Twilio-controlled | Tunable with `speechTimeout` / turn detection ([docs](https://www.twilio.com/docs/voice/conversationrelay/websocket-messages#prompt-message)) |
| Director + guard pre-check | ≤ 50 ms | Pure code, no network |
| LLM first token | ≤ 700 ms | Stream tokens; small stage directions |
| First sentence flushed to CR | ≤ 150 ms after first token | Flush on punctuation; CR recommends streaming tokens |
| **Total, our side** | **≤ 900 ms p50, ≤ 1.5 s p95** | Measured by the [event log](../components/event-log.md) |

## Barge-in (the caller interrupts)

```mermaid
sequenceDiagram
  actor C as Caller
  participant T as Conversation Relay
  participant G as Session gateway
  participant D as Director
  participant L as Phrasing LLM

  G-->>T: text tokens (Levi telling a story, interruptible=true)
  C->>T: starts talking over him
  T-->>T: stops TTS playback
  T->>G: interrupt {utteranceUntilInterrupt:"so Tempo jumped on the", durationUntilInterruptMs: 1840}
  G->>L: cancel in-flight generation
  G->>D: on_interrupt(heard_prefix)
  D->>D: truncate Levi's last turn in history to heard_prefix
  T->>G: prompt {voicePrompt:"wait who's Tempo?", last:true}
  G->>D: on_caller_turn
  D-->>G: next stage direction (acknowledge the cut, answer)
  G-->>T: "[laughs] Tempo's the studio cat. Allegedly."
```

Rules:

- **History reflects what the caller actually heard.** On `interrupt` we truncate Levi's turn to `utteranceUntilInterrupt`, so he never "remembers" saying something the caller never heard.
- **Hooks and tracks are interruptible too.** If a caller talks over a song, Levi stops and responds. The song is still saved, so it can be replayed later.
- **Sign-off** uses `interruptible=false`. Other replies, including the scripted safety response, remain interruptible.

## Tool calls

The LLM may *propose* actions through tool calls. The director decides whether they happen:

| Tool | Proposed when | Director checks |
|---|---|---|
| `remember(fact, kind)` | Caller states a name, preference, event | Is it about the caller? Not sensitive (health, finances, precise location)? Then write. |
| `open_loop(topic, ask_next_time)` | Something unresolved worth following up | ≤ 3 open loops per caller; oldest drops off |
| `close_loop(loop_id, outcome)` | Caller answers a follow-up | Loop exists |
| `offer_hook()` / `write_hook(subject)` | Moment feels earned / caller asked | Tier allowed; story has ≥ 2 concrete details; guard OK |
| `replay(query)` | "Sing that song again" | Fuzzy match in memory; disambiguate if needed |
| `request_track(hook_id)` | "Make the full version" | `BUDGET_PROFILE=paid`, caps not exceeded |
| `set_vibe(level)` | Caller signals or asks | Friendly styles only. A recognized under-18 disclosure ends the call. |
| `end_call()` | Goodbye detected | Win condition met, or caller insists |

## T2 produced track (paid profile)

```mermaid
sequenceDiagram
  participant D as Director
  participant Mu as Music engine
  participant EL as ElevenLabs Music
  participant S as Audio store
  participant G as Gateway
  participant T as Conversation Relay
  D->>Mu: compose(hook, genre pack) [async]
  D->>G: wait lines (interruptible, from lines/wait.yaml)
  Mu->>EL: POST /v1/music (composition_plan, music_v2_5)
  EL-->>Mu: mp3 bytes
  Mu->>S: save /audio/{track_id}.mp3 (unguessable id)
  Mu-->>D: ready(url)
  D->>G: "Okay. [whispering] Headphones on."
  G->>T: play {source:url, interruptible:true}
  Note over D: timeout 45 s → apologise in character, offer the hook instead, keep generating in background for replay next call
```
