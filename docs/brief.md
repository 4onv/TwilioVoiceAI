# The brief: restated, with open questions and verified facts

**Why this page matters:** every product detail on this site traces back to what the team wrote, or to a decision recorded in an ADR. If a detail traces to neither, it is invented and should be deleted. This page is that trace.

## The team's brief (restated)

| Field | Value | Source |
|---|---|---|
| Track | **2 — The Voice-First NPC** | Team |
| Concept | An AI singer you can call. Callers can ask it to create and perform songs. It remembers songs and preferences across calls and builds a personal relationship over time. | Team |
| Re-centering | **The persona is the product; music is the easter egg.** | Team, follow-up |
| Caller's role | A **late-night friend**. You call to talk, he remembers your life, and sometimes your story becomes a sung line. | Team decision (Q&A) |
| Identity | **Male** pop artist, **American** accent, **18+** audience with no upper bound | Team |
| Genre | **Pop** by default. Genre and persona must be pluggable and reusable across many calls without wearing thin. | Team |
| Default style | The brief asked for "chill toward male callers, slightly flirty toward female callers". This became a **caller-chosen vibe dial**: chill by default, playful or flirty-lite (PG-13) only when the caller signals it, never inferred from gender. | Team decision (Q&A), [ADR-007](adr/007-identity-and-vibe.md) |
| Reality | A **self-aware virtual artist**. In his world he openly lives on this phone line, so he can answer "are you an AI?" honestly without breaking character. | Team decision (Q&A), [ADR-007](adr/007-identity-and-vibe.md) |
| Music cadence | **Earned + on request.** He hums and sings fragments naturally. A personal hook comes when asked for or earned. A produced track is a rare unlock in the paid profile only. | Team decision (Q&A), [ADR-006](adr/006-music-tiers.md) |
| Win condition | Every call ends with **(a)** a memory written and **(b)** a moment delivered, both checked by code ([state machine](architecture/state-machine.md#win-condition)) | Derived from brief + Track 2 |
| Facts & data | Levi's life comes only from authored files: `lore.yaml` and `storyline.yaml`. Facts about the caller come only from what the caller said, stored in memory. | Architecture invariant |
| Memory | Name, vibe, preferences, open loops (things to follow up on), songs/hooks made together, lore already told | Team |
| Fallback | **Spoken-word mode:** the same character with no sung output. He speaks lyrics like a poet or freestyler. It is a config overlay ([Persona kit](concept/persona-kit.md#fallback-overlay)). | Team decision (Q&A) |
| Team | 4 builders, mixed experience, **Python-leaning** | Team |
| Budget | $25 Twilio promo credit. Outside Twilio, two swappable profiles: **free** ($0) or **paid** (≤ $30 total). | Team decision (Q&A), [Cost model](cost/model.md) |

## Open questions and assumptions (max 5)

!!! warning "Assumption A1: song quality on the phone"
    Phone audio is narrowband (about 8 kHz). Sung fragments from ElevenLabs v3/v4 audio tags, and full tracks, may sound thin. **Spike S1** in week 1 measures this on a real call. If it fails, we lean harder on spoken-word delivery.

!!! warning "Assumption A2: sung fragments via TTS audio tags"
    Twilio documents ElevenLabs v3/v4 audio tags as free-form ("the model interprets the text in the brackets") and ignores tags it doesn't recognise ([source](https://www.twilio.com/docs/voice/conversationrelay/voice-configuration#use-audio-tags-with-elevenlabs-v3-and-v4)). Whether `[singing softly]` or `[humming]` produces convincing singing is **not documented**. Spike S1 covers this too.

!!! warning "Assumption A3: promo credit lifetime"
    The [resources page](https://twilio.devpost.com/resources) says promo codes "expire January 25, 2027 at 5pm PT", but judging runs **Feb 4–16, 2027** ([rules](https://twilio.devpost.com/rules)). It is unverified whether credit that was already redeemed stays usable after the code expires. **Action (Lane D, week 1):** ask in the hackathon Discord, and budget a $5 personal top-up as the fallback ([Cost model](cost/model.md)).

!!! warning "Assumption A4: hosting during judging"
    The number must answer from submission (Jan 24) to Feb 16, which a laptop plus ngrok cannot do. Which free host supports long-lived WebSockets is a week-2 decision ([ADR-005](adr/005-hosting.md)).

!!! question "Open question Q1: name collisions"
    The character's name is **Levi** (team decision, 2026-12-14). Lane A checks there is no well-known pop artist performing as just "Levi" before the video is recorded (the [rules](https://twilio.devpost.com/rules) forbid IP/trademark violations). Lines avoid jokes that lean on the denim brand.

## Verified facts this design rests on

| Fact | Source |
|---|---|
| Conversation Relay (CR) handles STT, TTS, turn-taking and interruptions; our server exchanges JSON text over a WebSocket | [CR docs](https://www.twilio.com/docs/voice/conversationrelay) |
| Messages we can send: `text` (with `interruptible`, `preemptible`, `lang`), `play` (URL, `loop`, `interruptible`, `preemptible`), `sendDigits`, `language`, `config`, `hints`, `end` (with `handoffData`) | [WebSocket messages](https://www.twilio.com/docs/voice/conversationrelay/websocket-messages) |
| Messages we receive: `setup`, `prompt` (`voicePrompt`, `last`), `dtmf`, `interrupt` (`utteranceUntilInterrupt`, `durationUntilInterruptMs`), `info`, `error` | same |
| `applicationReconnect="true"` keeps the call alive on a WebSocket drop, buffers up to 500 events / 10 s, and sends `setup` with `connectionType: "reconnect"` | same |
| The WebSocket server must validate `X-Twilio-Signature` | same |
| If CR gets no speech it sends no `prompt`; silence must be handled by our own timer | same, "Handling caller silence" |
| 10 consecutive malformed messages make Twilio close the socket (error 64105) | same |
| ElevenLabs v3/v4 voices in CR use inline audio tags (`[laughs]`, `[sighs]`, `[whispering]`); SSML is not supported; `speed` must be 1.0 | [Voice configuration](https://www.twilio.com/docs/voice/conversationrelay/voice-configuration) |
| CR costs $0.07/min; US inbound local voice $0.0085/min; US local number $1.15/month | [Twilio pricing](https://www.twilio.com/en-us/products/conversational-ai/pricing), [US voice pricing](https://www.twilio.com/en-us/voice/pricing/us) |
| Free Twilio trials do not include CR; the $25 promo upgrades the account | [Resources](https://twilio.devpost.com/resources) |
| Usage triggers can call a webhook when spend crosses a threshold | [Usage triggers](https://www.twilio.com/docs/usage/api/usage-trigger) |
| ElevenLabs Music API is paid-plan only, costs $0.15 per generated minute, and accepts a prompt or a `composition_plan` with lyrics per chunk. **`music_v1` is deprecated 2027-01-31, inside the judging window**, so we use `music_v2_5` | [ElevenLabs compose](https://elevenlabs.io/docs/api-reference/music/compose), [streaming guide](https://elevenlabs.io/docs/eleven-api/guides/how-to/music/streaming), [pricing](https://elevenlabs.io/pricing/api) |
| Video < 3 min; no copyrighted music without permission; public open-source repo; phone number provided | [Rules](https://twilio.devpost.com/rules) |
| Judging criteria are equally weighted; judges may score from video and text only | [Rules](https://twilio.devpost.com/rules) |
