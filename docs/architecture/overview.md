# System overview

> **Target design.** This page describes the plan, not the prototype. For what runs today, see [Built today vs target](../api/index.md#built-today-vs-target) and the [call lifecycle](../architecture.md).

**Why you should care:** with four people building in parallel, the cheapest bug to fix is the one prevented by a clear boundary. This page answers one question for every part of the system: *whose job is this?*

## Invariants

These hold no matter what anyone ships. Breaking one needs an ADR.

1. **The LLM is the mouth; the director is the brain.** Every state transition happens in code. The LLM phrases a stage direction; it never decides what happens next, which facts exist, or whether a boundary applies.
2. **Facts come only from files or memory.** Facts about Levi come from `lore.yaml` and `storyline.yaml`. Facts about the caller come from caller memory. Anything else the LLM produces that sounds like a fact is a bug, and the [guard](../components/boundary-guard.md) post-check is there to catch it.
3. **Every call ends in a verifiable outcome:** memory written + moment delivered ([win condition](state-machine.md#win-condition)).
4. **Layers are swappable by config:** persona (`PERSONA_ID`), mode (`PERSONA_MODE`), LLM (`LLM_PROFILE`), music (`BUDGET_PROFILE`), and voice (`TTS_VOICE`). None of these swaps needs a code change.
5. **Levi never says a raw error.** Every failure maps to an in-voice line from `lines/recovery.yaml` ([runbook](../robustness/runbook.md)).
6. **Secrets live only in environment variables.** Phone numbers are stored only as HMAC hashes.

## System context

The system is drawn in three views: how a call **reaches** Levi, what happens **inside** our server on each turn, and the whole system at once.

### View 1: the call path

```mermaid
flowchart TB
  phone([Phone caller / judge])
  web([Browser call page])
  subgraph Twilio["Twilio ($25 credit)"]
    num[Phone number]
    cr["Conversation Relay<br/>ears + voice"]
    usage[Usage triggers]
  end
  subgraph Ours["Our server"]
    hook["/voice webhook<br/>signature · rate limit<br/>kill switch"]
    gw[Session gateway<br/>/ws]
    dir{{Director}}
    brain[["Inside the server<br/>(view 2)"]]
    store[Audio store]
    log[(Event log)]
    cost[Cost guard]
  end
  phone --> num --> hook
  web --> hook
  hook -->|TwiML| cr
  cr <-->|JSON text| gw
  gw --> dir
  dir --> brain
  gw --> log
  store -->|play URL| cr
  usage -->|webhook| cost
  cost -->|caps · kill switch| hook
```

### View 2: inside the server, one turn

```mermaid
flowchart TB
  dir{{Director<br/>the brain}}
  dir <--> guard[Boundary guard]
  dir <--> mem[(Caller memory)]
  dir --> core[Character core<br/>stage direction]
  kit[(Persona kit)] --> core
  core --> var[Variety engine]
  core --> story[Storyline clock]
  core --> llm[Phrasing LLM<br/>the mouth]
  dir -.earned moment.-> hw[Hook writer]
  hw --> llm
  hw -.T2, paid only.-> mus[Music engine]
  mus --> store[Audio store]
  subgraph Providers["Other providers (not Twilio credit)"]
    api[LLM API<br/>dev: free tier]
    el[ElevenLabs Music<br/>paid profile only]
  end
  llm --> api
  mus -.-> el
```

Read it top to bottom: the director decides, the guard and memory inform the decision, the character core builds the card, and the LLM says it. Music is a side branch that only the director can start.

### View 3: the whole system

This is the complete map: every component and every connection from Views 1 and 2 in one picture. Open it with the full-screen button (⛶) to read it comfortably.

```mermaid
flowchart TB
  subgraph Callers
    phone([Phone caller / judge])
    web([Browser call page])
  end

  subgraph Twilio["Twilio ($25 credit)"]
    num[Phone number]
    cr[Conversation Relay]
    usage[Usage triggers]
  end

  subgraph Ours["Our server (Python · FastAPI)"]
    subgraph Handling["Call handling"]
      hook["/voice webhook"]
      gw[Session gateway]
      cost[Cost guard]
      log[(Event log)]
    end
    subgraph Brain["The brain"]
      dir{{Director}}
      guard[Boundary guard]
      mem[(Caller memory)]
      core[Character core]
      var[Variety engine]
      story[Storyline clock]
      llm[Phrasing LLM]
    end
    subgraph Music["Music & audio"]
      hw[Hook writer]
      mus[Music engine]
      store[Audio store]
    end
  end

  subgraph Providers["Other providers (not Twilio credit)"]
    api[LLM API]
    el[ElevenLabs Music]
  end

  kit[(Persona kit)]

  phone --> num --> hook
  web --> hook
  hook -->|TwiML| cr
  cr <-->|JSON text| gw
  gw --> dir
  gw --> log
  dir <--> guard
  dir <--> mem
  dir --> core
  kit --> core
  core --> var
  core --> story
  core --> llm --> api
  dir --> hw --> llm
  hw -.T2.-> mus -.-> el
  mus --> store
  store -->|play URL| cr
  usage -->|webhook| cost
  cost --> hook
```

| Group | Paid from | Owner |
|---|---|---|
| Twilio number, Conversation Relay, usage triggers | $25 Twilio credit | Lane D |
| Webhook, gateway, audio store, cost guard | our host | Lanes D and B |
| LLM API, ElevenLabs Music | other providers (free tier / paid profile) | Lanes B and A |

## Component map by lane

| Lane | Components |
|---|---|
| **A: Agent behavior & conversation design** | [Character core](../components/character-core.md) (kit content), [Variety engine](../components/variety-engine.md) (rules), [Storyline clock](../components/storyline-clock.md) (content), regression transcripts |
| **B: Core engine & tools** | [Session gateway](../components/session-gateway.md), [Director](../components/director.md), [Phrasing LLM](../components/phrasing-llm.md), [Boundary guard](../components/boundary-guard.md), [Hook writer](../components/hook-writer.md), [Music engine](../components/music-engine.md) |
| **C: Memory & feedback** | [Caller memory](../components/caller-memory.md), [Event log](../components/event-log.md), [Sim harness](../components/sim-harness.md), metrics, weekly review |
| **D: Platform, voice & judge experience** | [Voice entry](../components/voice-entry.md), [Conversation Relay session](../components/conversation-relay.md), [Audio store](../components/audio-store.md), [Cost guard](../components/cost-guard.md), [Browser call page](../components/browser-call-page.md), [Config & secrets](../components/config-secrets.md), hosting, demo video |

## Proposed repository layout

This is the target layout. Today the code is the `levi/` package, `tests/`, `examples/` and `frontend/`, with one persona file at `personas/levi.yaml`.

```text
app/
  main.py                 # FastAPI: /voice, /ws, /audio, /usage-hook, /health
  gateway.py              # WebSocket session + reconnect
  director/               # state machine, scenes, win-condition check
  character/              # kit loader, stage-direction compiler, variety, storyline
  guard/                  # pre-check (caller input) + post-check (Levi output)
  llm/                    # adapter interface + providers (gemini, anthropic, fake)
  music/                  # hook writer, validator, music port + adapters
  memory/                 # MemoryPort + sqlite adapter
  observability/          # event log, metrics
  cost/                   # caps, kill switch, usage webhook
personas/                 # the kit (Lane A)
tests/
  transcripts/            # adversarial regression fixtures (YAML)
  unit/
sim/                      # text harness CLI
web/                      # browser call page
docs/                     # this site
```
