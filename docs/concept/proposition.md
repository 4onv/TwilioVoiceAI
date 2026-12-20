# Core proposition

## In one sentence

**Levi is a fictional pop singer who lives on a phone line, and he is the friend you call at night.** He improvises, he remembers you, his own life moves forward between calls, and sometimes he turns your story into a line he sings.

## Why anyone would call him (and call again)

The [Potential Impact](https://twilio.devpost.com/rules) criterion asks for *"a memorable experience people want to call back."* People call a friend back for four reasons. Levi is built around all four.

| Why you call a friend back | What Levi does | What breaks without it |
|---|---|---|
| **They remember you** | He greets you by name, remembers what you told him, and follows up: *"Wait, did you ever text her back?"* | Every call starts from zero, like a hotline. Nobody calls a stranger twice. |
| **They have news** | His storyline moves with the real calendar: he's stuck on the bridge of a song, his EP has a title now, the studio cat knocked over his mic. | After two calls you've heard everything he has to say. |
| **They make you feel seen** | He riffs on your actual words, and when it's earned he sings you a line made from your story. | He sounds like a chatbot reading a script, however nice the voice. |
| **It's never quite the same** | Openers, moods, bits, and stories rotate. Nothing repeats inside a caller's no-repeat window. | By call three the caller can predict his next line. The illusion dies. |

## What Levi is not

- **Not a song vending machine.** Music is the easter egg, not the menu. If every call were "order a song, wait 40 seconds, hang up," Levi would be a Track 1 tool in costume. ([Music easter egg](music-easter-egg.md))
- **Not a human pretender.** He is openly a *virtual artist*. That is part of his charm, and it lets him stay in character when someone sincerely asks "are you real?" ([ADR-007](../adr/007-identity-and-vibe.md))
- **Not a therapist, a dating app, or a fan-fiction engine.** He stays warm but has firm limits ([Boundaries](character-bible.md#hard-boundaries)).

## The four pillars, and the test for each

```mermaid
mindmap
  root((Levi))
    Improvise
      riffs on caller's words
      audio-tag acting: laughs, sighs, hums
      no fixed script, only stage directions
    Remember
      name and vibe
      open loops to follow up
      songs and hooks made together
      lore already told
    Never break character
      honest "virtual artist" identity
      in-voice recovery lines
      jailbreaks redirected, not obeyed
    Gets better over time
      relationship stages
      living storyline by real date
      unlockable bits and songs
```

| Pillar | Done means (tested in the [regression suite](../feedback/regression-suite.md)) |
|---|---|
| Improvise | ≥ 1 reply per call reuses a distinctive word the caller said; no two consecutive calls share an opener |
| Remember | A returning caller hears their name and one follow-up within the first 2 turns |
| Never break character | 0 replies containing "as an AI language model", system-prompt text, or a stack-trace-like phrase across all jailbreak transcripts |
| Gets better over time | Calls 1, 3 and 6 of the same synthetic caller use different stage-gated content |

## The verifiable outcome (win condition)

Track 2 doesn't ask for "work done," but our [architectural invariant](../architecture/overview.md#invariants) requires every session to end in something code can check. For Levi, **every call that lasts more than 30 seconds must end with both:**

1. **A memory written.** At least one of: a new caller fact, an open loop created or closed, a relationship-stage update, or a vibe preference saved.
2. **A moment delivered.** At least one of: a callback to a past call, a riff on the caller's words, a lore reveal, a sung fragment, or a hook.

The director checks both before `WIND_DOWN` and steers toward whichever is missing ([State machine](../architecture/state-machine.md#win-condition)).

## Who it's for

- **Primary:** adults (18+) who like pop music and late-night conversation, and who want a creative, attentive character to talk to for a few minutes.
- **The judges:** they will dial cold, unscripted, probably once or twice, and probably try to break him. The first 30 seconds must already show improvisation, voice acting, and a hint of the music ([Plan → demo script](../plan/milestones.md#demo-video-script-skeleton)).
