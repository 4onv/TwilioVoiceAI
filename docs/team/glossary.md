# Glossary

Plain-language definitions of every term and acronym on this site. If you hit a word that isn't here, add it in your next PR.

| Term | Plain meaning |
|---|---|
| **ADR** (Architecture Decision Record) | A short document recording a big decision: the options, the trade-offs, and what changing our mind would cost. |
| **Adapter / port** | A *port* is a plug shape (an interface); an *adapter* is a specific thing that fits it. `MusicPort` is the shape; the ElevenLabs adapter and the no-music adapter both fit. |
| **Agent Connect (TAC)** | Twilio's way to connect an agent hosted elsewhere to phone calls and other channels. We chose Conversation Relay instead ([ADR-001](../adr/001-voice-stack.md)). |
| **ASR / STT** (Automatic Speech Recognition / Speech-to-Text) | Turning the caller's voice into text. Conversation Relay does this for us. |
| **Audio tags** | Bracketed directions like `[laughs]` or `[whispering]` inside text, which ElevenLabs v3/v4 voices perform instead of reading aloud. |
| **Barge-in** | The caller talks while Levi is talking; Levi stops and listens. |
| **Bit** | A small set piece Levi can run, such as a rhyme duel or finish-my-lyric. |
| **Callback** | Levi referencing something the caller said on an earlier call. |
| **Canned mode** | Emergency mode where Levi uses pre-written lines because the LLM is down. |
| **Composition plan** | The structured song blueprint (sections, lyrics, styles, durations) sent to ElevenLabs Music for a T2 track. |
| **Conversation Relay (CR)** | Twilio's managed voice layer: it listens, speaks, handles turn-taking and interruptions, and sends us text over a WebSocket. |
| **Director** | Our state machine; it decides what each moment of the call is for. "The brain." |
| **Dogfooding** | Using our own product ourselves, as real users. Our weekly team calls. |
| **DTMF** | The tones a phone keypad sends. Pressing 0 ends the call. |
| **E.164** | The international phone number format, such as `+14155550100`. |
| **Event log** | A file with one line per thing that happened during a call. The flight recorder. |
| **Fallback overlay** | `modes/spoken-word.yaml`; switches Levi to spoken delivery with no singing, via one setting. |
| **Fixture** | A saved input used by tests, here a scripted conversation (transcript) in YAML. |
| **Flavor** | Tonight's mood in the Booth, picked per call to keep calls fresh. |
| **Fragment (T0)** | A hummed or half-sung line inside normal speech. |
| **Guard** | Code that checks caller input and Levi's output against the hard boundaries. |
| **Hash / HMAC / pepper** | A one-way scramble of a phone number using a secret (the pepper), so we can recognise callers without storing their number. |
| **Hook (T1)** | A short 2–4 line original song about the caller, sung by Levi's TTS voice and saved for replay. |
| **Intent** | A label for what the caller wants this turn (e.g., `sing_request`, `goodbye`). |
| **Kill switch** | One setting that makes the phone line answer "studio closed" without starting an AI session, to stop spending. |
| **Kit** | The persona kit: YAML files that define a character. |
| **LLM** (Large Language Model) | The AI model that writes Levi's words. "The mouth." |
| **Lore** | Authored facts about Levi's life; the only things he may say about himself. |
| **Mermaid** | A text format for diagrams that the docs site renders as pictures. |
| **ngrok** | Gives your laptop a temporary public web address so Twilio can reach it. |
| **Open loop** | Something unresolved Levi will ask about next call ("did you get Saturday off?"). |
| **p50 / p95** | Median / 95th percentile. "p95 ≤ 1.5 s" means 95% of cases are at most 1.5 seconds. |
| **PSTN** | The regular phone network (as opposed to calling from a browser). |
| **Scene** | A state in the director's state machine, with a goal. |
| **Seed** | A starting number that makes "random" choices repeatable. |
| **Sim harness** | Our text-only simulator for talking to Levi without a phone call. |
| **Spike** | A short, time-boxed experiment to answer one question before committing. |
| **Stage** | The relationship level: `stranger`, `regular`, `friend`. |
| **Stage direction** | The small per-turn instruction bundle we send to the LLM. |
| **Storyline** | Dated beats of Levi's life that move with the real calendar. |
| **T0 / T1 / T2** | Music tiers: fragment / hook / produced track ([music](../concept/music-easter-egg.md)). |
| **TTFA** (Time To First Audio) | How long from the caller finishing a sentence to Levi starting to speak. |
| **TTR** (Time To Recover) | How long from a failure to the call working normally again. |
| **TTS** (Text-to-Speech) | Turning Levi's text into his voice. |
| **TwiML** | Twilio's small XML instructions for handling a call. |
| **TwiML Bin** | A static TwiML document hosted by Twilio. Our fallback when our server is down. |
| **Usage trigger** | A Twilio feature that calls our webhook when spending crosses a threshold. |
| **Vibe dial** | Levi's tone level: chill → warm → playful → flirty-lite. Set by the caller's signals. |
| **VitePress** | The tool that turns these Markdown files into this website. |
| **Webhook** | A URL Twilio calls to ask our server what to do. |
| **WebSocket** | A long-lived two-way connection between programs, used for the whole call. |
| **Win condition** | What every call must achieve: memory written + moment delivered. |
