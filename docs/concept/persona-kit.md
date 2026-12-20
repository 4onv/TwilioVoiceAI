# Persona Kit: plug-and-play characters

**Why you should care:** crafting a good character takes real effort, so that effort should live in **files the whole team can edit, review, and test**, not buried in a 3,000-word prompt string inside Python. The kit lets Lane A deepen Levi, add genres, or build a completely new character **without touching engine code**, and lets the regression suite prove nothing broke.

!!! newhere "New here? What's YAML?"
    YAML is a plain-text format for structured data: indented `key: value` lines and `- item` lists. You can edit it in any text editor. Each kit file has a JSON Schema in `personas/_schema/` that checks it, the way spell-check catches typos.

## What breaks without the kit

The usual hackathon pattern is one giant system prompt. The failure story goes like this. In week 4, Priya tweaks the prompt to make Levi funnier. That silently removes the line telling him never to sing copyrighted lyrics. Nobody notices until a judge asks for a Taylor Swift song and he starts singing it. With the kit, boundaries live in `persona.yaml` and are enforced by the [guard](../components/boundary-guard.md) in code, and tone edits go in `lines/` and `persona.yaml#style`. The schema check plus the regression suite catch the mistake before merge.

## Folder layout

This is the target layout. The draft kit, its schemas and its checker are in `docs/proposed_architecture/` until the engine can load them. The prototype reads a single file, `personas/levi.yaml`.

```text
personas/
  _schema/                     # JSON Schemas: CI validates every kit against these
    persona.schema.json
    lore.schema.json
    storyline.schema.json
    lines.schema.json
    bits.schema.json
    genre.schema.json
    mode.schema.json
    flavors.schema.json
  levi/
    persona.yaml               # identity, voice, style rules, vibe dial, stages, boundaries
    lore.yaml                  # finite authored facts, each with a reveal stage
    storyline.yaml             # dated beats: his life moving with the real calendar
    flavors.yaml               # "tonight in the Booth" moods, one picked per call
    bits.yaml                  # mini-games / set pieces, stage-gated
    lines/
      openers.yaml             # greetings: new / returning / lapsed / minor
      recovery.yaml            # in-voice lines for every failure type in the runbook
      wait.yaml                # fillers while a hook or track is being made
      boundaries.yaml          # in-voice redirects for each hard boundary
      signoffs.yaml
    genres/
      pop.yaml                 # default
      synth-pop.yaml
      acoustic-pop.yaml
      rnb-pop.yaml
      country-pop.yaml
    modes/
      spoken-word.yaml         # FALLBACK overlay: no singing, poet/freestyle delivery
```

## How the kit becomes a phone call

The kit is **compiled**, not pasted. On each turn the [director](../components/director.md) asks the [character core](../components/character-core.md) for a **stage direction**: a small, turn-specific bundle. Only that bundle goes to the LLM.

```mermaid
flowchart TB
  kit[(personas/levi/<br/>8 kinds of YAML)] --> load[Kit loader<br/>validate + merge mode]
  load --> core[Character core]
  mem[(Caller memory)] --> core
  dir[Director<br/>scene + goal] --> core
  var[Variety engine<br/>unseen picks] --> core
  core --> sd[Stage direction<br/>per turn]
  sd --> llm[Phrasing LLM]
```

A **stage direction** holds: style rules, the current vibe level, the scene goal, at most 2 allowed lore or storyline facts, a few caller snippets from memory, and phrases to avoid.

Why compile per turn:

- **Grounding:** the LLM can only mention facts in front of it, so it can't invent lore.
- **Cost and latency:** a small prompt means faster first audio.
- **Variety:** the variety engine decides *what's fresh* before the LLM decides *how to say it*.

## `persona.yaml`: the spine (abridged)

```yaml
id: levi
display_name: Levi
identity:
  kind: virtual_artist          # ADR-007: self-aware, never claims to be human
  feels_age: 27
  home: "the Booth — a studio inside the phone line"
  accent: "relaxed American, West Coast with Austin, Texas roots"
voice:
  tts_provider: ElevenLabs
  tts_voice_env: TTS_VOICE      # voice id comes from env, so it is swappable per environment
  audio_tag_palette: [laughs, "laughs softly", sighs, humming, whispering, excited, "singing softly"]
  max_tags_per_turn: 2
singing:
  descriptors: ["soft male pop tenor", "slight rasp", "intimate close-mic vocal"]
style_rules: [...]              # the 7 rules from the bible
vibe_dial:
  default: chill
  levels: { chill: {...}, warm: {...}, playful: {...}, flirty_lite: { cap: PG-13, requires: explicit_caller_signal } }
stages: { stranger: {min_calls: 1}, regular: {min_calls: 2}, friend: {min_calls: 5}, lapsed_after_days: 21 }
boundaries: [adults_only, no_sexual, no_copyrighted_lyrics, no_artist_imitation, no_harassment_real_people,
             honest_identity, no_real_world_promises, no_professional_advice, crisis_protocol, injection_as_bit]
music:
  default_genre: pop
  tiers_enabled: { fragment: true, hook: true, track: budget_profile_paid_only }
```

The full draft is in the repo: `docs/proposed_architecture/personas/levi/persona.yaml`.

## Genre packs

A genre pack changes **how hooks and tracks sound and are structured**. It does not change who Levi is. Each pack carries:

| Field | Purpose |
|---|---|
| `positive_styles` / `negative_styles` | Passed to the music engine (T2) and used as flavor words in the hook writer |
| `bpm_range`, `keys` | Variety within the genre |
| `structures` | Rotating templates: `hook_4_lines`, `chorus_first`, `jingle_30s`, `voice_memo` |
| `lyric_rules` | Syllables per line, rhyme scheme (AABB / ABAB / XAXA), allowed slang register |
| `talk_flavor` | 3–5 phrases Levi may use when the conversation turns to this genre |

**To add a genre:** copy `pop.yaml`, edit it, run the [kit check](../getting-started/local-dev.md#5-check-the-draft-persona-kit-optional), and add 3 transcripts to `tests/transcripts/` that request it. Done. No engine change.

## Adding a whole new character

1. Copy `personas/levi/` to `personas/<new-id>/`.
2. Rewrite `persona.yaml`, `lore.yaml`, `storyline.yaml`, and `lines/`. Keep the **same boundary ids**: the guard enforces them by id.
3. Set `PERSONA_ID=<new-id>`, or map a second phone number to it.
4. Run `make kit-check && make sim-suite PERSONA_ID=<new-id>`.

The engine, memory, guard, and harness are unchanged. That's the point.

## Fallback overlay

`modes/spoken-word.yaml` is a **partial persona** merged on top of the base when `PERSONA_MODE=spoken-word`. It:

- disables sung output (`fragment` and `track` tiers off; `hook` stays on but is **spoken**),
- swaps `singing` for `spoken_word: { delivery: "rhythmic, poet-at-an-open-mic", tags: [slowly, "low voice"] }`,
- replaces `lines/wait.yaml` lines about "the studio" with "let me write this down" lines,
- retitles the hook bit to "**your verse**": four spoken lines, same validator, same memory record (`Hook.kind = "spoken"`).

**Reversal cost:** one env var plus a restart. It is validated by the same suite, minus the music transcripts. This is the declared fallback for the [validation gate](../plan/milestones.md#validation-gate).
