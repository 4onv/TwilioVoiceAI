# Conversation Relay session

> **Status: built on our side, unverified on a real call.** Twilio hosts this layer. We return the TwiML and handle `/ws` messages. Only simulated-Twilio tests exist.

## 1. Purpose
Twilio's managed voice layer. It turns caller speech into text, turns Levi's text into his ElevenLabs voice, detects turn ends, and handles barge-in ([docs](https://www.twilio.com/docs/voice/conversationrelay)).

## 2. In plain words
It's the **sound engineer in the booth**. It listens through the mic and types out what the caller says, it reads Levi's lines aloud in his voice, and the moment the caller talks over him it cuts his mic and tells us.

## 3. Why it exists
- It gives us speech recognition, a natural voice, turn-taking, and interruption handling **without building an audio pipeline**. That covers four of the *Technological Implementation* checks in one component ([rules](https://twilio.devpost.com/rules)).
- **Voice is the character.** Twilio calls voice configuration "your Track 2 secret weapon" ([resources](https://twilio.devpost.com/resources)). ElevenLabs v3/v4 audio tags (`[laughs]`, `[sighs]`, `[whispering]`) let Levi *act* ([voice config](https://www.twilio.com/docs/voice/conversationrelay/voice-configuration#use-audio-tags-with-elevenlabs-v3-and-v4)).

## 4. If it didn't exist
We'd use raw Media Streams: stream audio to our own STT, run our own voice-activity detection, synthesize TTS, and stream audio back. Two teammates spend three weeks on echo, jitter, and interruption bugs. The persona gets the leftover week, and we enter Track 2 with a well-engineered pipe and a thin character.

## 5. When it fails at runtime
| | |
|---|---|
| **Blast radius** | The current call, or all calls if Twilio-side. |
| **Detection** | `error` messages over the WebSocket, with codes ([table](https://www.twilio.com/docs/voice/conversationrelay/websocket-messages#conversation-relay-error-codes)): 64111/64112 TTS errors (session continues), 64114 ASR connection (ends session), 64109 concurrency limit, 64105 WebSocket ended. |
| **Recovery** | TTS error → resend the line without audio tags (tags are the likeliest cause), then fall back to a plainer voice via a `config` message. 64109 → the webhook lowers the admitted concurrency. A session that ended → the caller redials and memory restores context ("We got cut off. You were telling me about…"). |
| **TTR target** | TTS retry ≤ 2 s; redial restores context on the first turn. |
| **Owner** | Lane D (config), Lane B (message handling) |

## 6. Interface contract
- **We receive:** `setup`, `prompt{voicePrompt,last,lang}`, `interrupt{utteranceUntilInterrupt,durationUntilInterruptMs}`, `dtmf`, `info`, `error`.
- **We send:** `text{token,last,interruptible,preemptible}`, `play{source,loop,interruptible,preemptible}`, `config`, `hints`, `end{handoffData}`.
- **Config owned here:** voice id, `transcriptionLanguage=en-US`, `hints` (Levi, Tempo, the Booth, Biscuit, plus the caller's name once known), `interruptible`, turn detection settings.
- **Known limit:** 10 consecutive malformed messages close the socket. The gateway validates every outgoing message against a schema.

## 7. Owner + definition of done
**Lane D.** Done when: the voice is chosen by a team listening session (3 candidates, blind vote); audio tags are tested (which tags read well on the phone is documented in `personas/levi/persona.yaml#voice.audio_tag_palette`); hints are set; each error code in the table has a handler with a unit test using recorded message fixtures.
