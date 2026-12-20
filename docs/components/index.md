# Components

Every component has a dossier with the **same seven sections**, so you always know where to look:

1. **Name + purpose**: one line.
2. **In plain words**: what it is, with an everyday analogy and no jargon.
3. **Why it exists**: what it does for the product and for the [judging criteria](https://twilio.devpost.com/rules).
4. **If it didn't exist**: a concrete failure story.
5. **When it fails at runtime**: blast radius, detection, recovery, time-to-recover (TTR) target, owner.
6. **Interface contract**: inputs, outputs, events emitted and consumed.
7. **Owner + definition of done**

| Component | Lane | One line |
|---|---|---|
| [Voice entry & webhook](voice-entry.md) | D | Answers the phone and decides whether the call gets in |
| [Conversation Relay session](conversation-relay.md) | D | Twilio's ears and voice: speech-to-text, text-to-speech, interruptions |
| [Session gateway](session-gateway.md) | B | Our end of the WebSocket; keeps a call's session alive across drops |
| [Conversation director](director.md) | B | The brain: decides what each moment is for |
| [Character core](character-core.md) | A (content) / B (compiler) | Turns the persona kit + memory into a per-turn stage direction |
| [Phrasing LLM adapter](phrasing-llm.md) | B | The mouth: says the stage direction in Levi's voice |
| [Variety engine](variety-engine.md) | A | Keeps every call fresh for each caller |
| [Storyline clock](storyline-clock.md) | A | Moves Levi's life forward with the real calendar |
| [Caller memory](caller-memory.md) | C | Who each caller is to Levi |
| [Boundary guard](boundary-guard.md) | B | Enforces the hard limits in code, before and after the LLM |
| [Hook writer](hook-writer.md) | B | Writes and validates the caller's personal sung hook |
| [Music engine](music-engine.md) | B | Optional produced tracks (paid profile) behind a swappable port |
| [Audio store](audio-store.md) | D | Serves generated audio to Conversation Relay |
| [Event log & transcripts](event-log.md) | C | The flight recorder for every call |
| [Simulation harness](sim-harness.md) | C | Text-only calls and the regression suite, for free |
| [Cost guard & kill switch](cost-guard.md) | D | Keeps the $25 alive and stops abuse |
| [Browser call page](browser-call-page.md) | D | Lets teammates and judges call from a browser |
| [Config & secrets](config-secrets.md) | D | One place for settings; no secret ever in git |
