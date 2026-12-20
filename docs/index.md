# Levi — The Late-Night Line

Levi is a virtual pop singer on a phone line. Tell him about tomorrow’s audition and give him permission to remember it. When you call back, he asks how it went. Music generation and song replay are planned.

**Testing the shared number?** Follow the [first phone call checklist](getting-started/first-call.md) for setup, checks, live testing and cleanup.

**Working on the prototype?** Start with [backend development](guides/backend.md) or [frontend integration](guides/frontend.md). Review [test coverage](guides/testing.md), [deployment and rollback](guides/deployment.md) and [performance results](guides/performance.md) before a live demo.

This site is the team's **single shared picture** of what we're building, why each part exists, and what to do when something breaks. It is not paperwork written after the fact. If two of us disagree about how something works, the docs decide. If the docs are wrong, we fix the docs first (see [Decision protocol](team/decision-protocol.md)).

!!! newhere "New here? Read in this order"
    1. [Core proposition](concept/proposition.md): what Levi is and why anyone calls back (10 min).
    2. [Run it locally](getting-started/local-dev.md): talk to Levi in text in a few minutes, then place a real call (30 min).
    3. [Four lanes](team/lanes.md): find your lane and its contracts.
    4. [Glossary](team/glossary.md): keep it open in a tab. Project terms and acronyms are defined there.

!!! newhere "Reading the diagrams"
    Every diagram has a **full-screen button** (⛶, top right). In full screen, **Zoom in** enlarges the diagram, scrolling moves around it, and **Esc** closes it.

!!! warning "Plan and prototype are different things"
    Most of this site describes the **target** design. A smaller prototype already runs. [Built today vs target](api/index.md#built-today-vs-target) lists the differences, and the [Existing API](api/index.md) section documents the code as it is.

## Why this project can win

The hackathon's [Track 2 brief](https://twilio.devpost.com/resources) says what a great Voice-First NPC looks like: *"a character who improvises in the moment, remembers past conversations, and never breaks character. Consider the experience you're building and how it gets better over time."* That sentence is our spec. Each clause has an owner and a test:

| Track 2 clause | What Levi does | Where it lives | How we prove it |
|---|---|---|---|
| Improvises in the moment | Riffs on your words, reacts in his voice with `[laughs]`, `[sighs]`, and hums | [Director](components/director.md) + [Phrasing LLM](components/phrasing-llm.md) + [Variety engine](components/variety-engine.md) | Regression suite: no two calls in a row share an opener |
| Remembers past conversations | Your name, your news, the thing he promised to ask about | [Caller memory](components/caller-memory.md) + open loops | Returning-caller transcripts: the follow-up happens in the first 30 s |
| Never breaks character | Even "are you an AI?" gets an honest answer *as Levi* | [ADR-007](adr/007-identity-and-vibe.md) + [Boundary guard](components/boundary-guard.md) | 0 character breaks across the jailbreak suite |
| Gets better over time | Relationship stages, a living storyline, earned songs | [Storyline clock](components/storyline-clock.md) + [Character core](components/character-core.md) | Call 1, 3 and 6 of the same caller sound different |

The judges score five criteria, [equally weighted](https://twilio.devpost.com/rules): Technological Implementation, Design, Potential Impact, Innovation, and Presentation. They may score from the video and write-up alone, so the demo video is a first-class deliverable ([Plan](plan/milestones.md)).

## The four things we optimise for, in order

1. **Architecture.** The LLM is the mouth, the [director](components/director.md) is the brain, and the [persona kit](concept/persona-kit.md) is the soul. No part does another part's job.
2. **Robustness.** Real callers interrupt, mumble, go silent, and try to break him. Every one of those cases has a rehearsed path in the [runbook](robustness/runbook.md).
3. **Fast recovery.** Every failure comes back to a working conversation within seconds, *in Levi's voice*. A stack trace is never what the caller hears.
4. **Feedback-driven modeling.** Prompts, lines, and state transitions change only when recorded calls show they should ([Feedback loop](feedback/loop.md)).

## The 60-second tour

```mermaid
flowchart LR
  caller([Caller: phone or browser]) --> twilio[Twilio number + Conversation Relay<br/>speech-to-text, voice, interruptions]
  twilio <-->|text over WebSocket| gw[Our server]
  gw --> director{{Director<br/>the brain: decides what happens}}
  director --> kit[(Persona kit<br/>who Levi is)]
  director --> mem[(Caller memory<br/>who you are to him)]
  director --> llm[Phrasing LLM<br/>the mouth: says it in his voice]
  director --> guard[Boundary guard]
  director -.earned moment.-> hook[Hook writer → sung line]
  hook -.paid profile only.-> music[Music engine → full track]
```
