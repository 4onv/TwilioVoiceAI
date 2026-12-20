# Local development topology

**Why you should care:** voice minutes cost money and phone calls are slow to iterate on. Most work happens **in text, on your laptop, for free**. Real calls are only for checking things that text can't (voice, timing, barge-in).

```mermaid
flowchart TB
  subgraph Laptop["Your laptop"]
    sim[Sim harness<br/>text only · $0]
    app[FastAPI app<br/>:8080]
    data[(SQLite +<br/>personas/)]
    sim --> app
    app --> data
  end
  app <--> ngrok[ngrok tunnel]
  subgraph Twilio["Twilio (costs credit)"]
    cr[Conversation Relay]
    num[Dev number]
    twapp[TwiML App]
  end
  ngrok <-->|webhook + wss| cr
  phone([Your phone]) --> num --> cr
  browser([Browser page<br/>/call]) --> twapp --> cr
  app --> llm[LLM API]
  app -.paid only.-> el[ElevenLabs Music]
```

- **Sim harness** runs the same director with a fake Conversation Relay, so it costs nothing on Twilio.
- **FastAPI app** serves `/voice`, `/ws` and `/audio`; data lives in `data/levi.sqlite`, the character in `personas/`.
- **ngrok** gives the laptop a public `https://…ngrok-free.app` address so Twilio can reach it.

## The testing ladder: cheapest rung first

| Rung | What you test | Cost | When |
|---|---|---|---|
| 1. Unit tests | Director transitions, guard rules, validator, memory | $0 | Every change |
| 2. **Sim harness** (text) | Full conversations against fixtures, with fake or dev LLM | $0 Twilio; LLM free tier | Every persona or prompt change |
| 3. Sim harness + `--voice-preview` | Listen to Levi's lines via local TTS preview (optional) | $0 | Tuning delivery |
| 4. Browser call page | Real CR: voice, barge-in, latency | CR minutes | After rung 2 passes |
| 5. Real phone call | PSTN audio quality, judges' path | CR + PSTN minutes | Weekly dogfood, pre-demo |

**Rule:** you don't climb a rung until the one below passes. Calls end when the thing you were checking works. Hang up.

## Two common gotchas

- **ngrok URL changed.** Free ngrok URLs change on restart. Update `PUBLIC_BASE_URL` in `.env` *and* the number's voice webhook in the Twilio Console (the planned `make twilio-point` will do both).
- **Signature validation fails behind ngrok.** Validate against the **public** URL (`PUBLIC_BASE_URL + path`), not `localhost`.
