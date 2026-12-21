# ADR-001: Conversation Relay vs Agent Connect

- **Status:** Proposed (ratify at the week-0 team meeting)
- **Date:** 2026-12-14
- **Proposer:** Lane D

## Context
The hackathon accepts Conversation Relay (CR), Twilio Agent Connect (TAC), Media Streams, or Elastic SIP Trunking. CR and TAC are both "recommended" ([resources](https://twilio.devpost.com/resources)). Our product is a **character** whose value lies in voice acting, timing, interruption handling, sung moments, and tight control over what the LLM is told each turn. The team is Python-leaning with mixed experience.

## Options
1. **Conversation Relay.** Twilio handles STT, TTS (including ElevenLabs voices with audio tags), turn-taking, and barge-in. Our server exchanges JSON text over a WebSocket. We can `play` audio URLs mid-call. Python starter: [twilio-cr-gemini-python](https://github.com/rishabkumar7/twilio-cr-gemini-python).
2. **Agent Connect.** Twilio connects an agent we host (on AWS, Google Cloud, Azure, or OpenAI) to Voice and other channels. It fits naturally with Conversation Orchestrator/Memory ([quickstart](https://www.twilio.com/docs/conversations/agent-connect/quickstart)). Best for "agents that already exist" or that are multi-channel.
3. **Media Streams + speech-to-speech model.** Raw audio both ways. Maximum control and maximum work.

## Trade-offs
| Criterion | CR | TAC | Media Streams |
|---|---|---|---|
| Per-turn control of prompt/state (our director) | **Full**: we own every turn | Agent framework owns the loop; possible but less direct | Full |
| Voice acting (ElevenLabs v3/v4 audio tags) | **Documented** ([voice config](https://www.twilio.com/docs/voice/conversationrelay/voice-configuration)) | Depends on the agent stack | Depends on the model |
| Play a generated song mid-call | **`play` message** ([docs](https://www.twilio.com/docs/voice/conversationrelay/websocket-messages#play-media-message)) | Unverified | We'd stream audio ourselves |
| Interruptions | Built in (`interrupt` event with heard prefix) | Built in | We build it |
| Python starter | **Yes** | Yes (Google/Gemini Live sample) | Yes |
| Multi-channel (SMS etc.) | No | **Yes** | No |
| Native Twilio Memory integration | Manual | **Natural fit** | Manual |
| Learning curve for beginners | **Low**: one WebSocket, JSON messages | Medium: agent framework + cloud | High |
| Cost | $0.07/min + voice | Unverified for this use | Voice + model |

## Decision
**Conversation Relay.** Our differentiator is the character's moment-to-moment behavior. CR gives us direct control of every turn, documented audio-tag voice acting, and a `play` message for songs, at the lowest complexity for a mixed-experience Python team. TAC's strengths (multi-channel, existing agents, managed memory) aren't what we're scored on as a Voice-First NPC.

## Consequences
- We build our own director, memory, and guard. That is our "non-trivial code" for the Technological Implementation criterion.
- No SMS follow-ups (which also avoids US A2P 10DLC registration delays).

## Reversal cost
**Medium.** The director, character core, memory, and guard don't depend on CR. Only the [session gateway](../components/session-gateway.md) and [voice entry](../components/voice-entry.md) would be rewritten for TAC, about 3–4 dev-days. The latest realistic reversal is **Jan 3, 2027**.

## As built (Dec 21)
The prototype uses Conversation Relay: `/voice` returns TwiML and `/ws` carries the text. This is verified by simulated-Twilio tests only. No real phone call has been recorded, so this ADR stays **Proposed** until the team ratifies it.
