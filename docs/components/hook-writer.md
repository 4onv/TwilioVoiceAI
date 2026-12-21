# Hook writer

> **Status: not built.** Song requests get a spoken reply.

## 1. Purpose
Writes a short, original, personal hook (2–4 lines) from the caller's story under the rules of a genre pack, validates it, and returns it for Levi to sing (T1). For `TRACK`, it also expands an approved hook into a composition plan (T2).

## 2. In plain words
It's **the songwriter's notebook with a strict editor**. Levi scribbles four lines about your night. The editor checks they're actually about you, they're original, they scan, and nothing in them crosses a line. Then he sings them.

## 3. Why it exists
- It is the brief's signature moment ("create an original song about the caller") in its cheapest, fastest form: instant, $0, and memorable. That supports the *Innovation* and *Potential Impact* criteria.
- Validation keeps the music easter egg from becoming the place where boundaries break (copyrighted lyrics, harassment songs).

## 4. If it didn't exist
Hooks come straight from the chat LLM mid-conversation. Sometimes they're 14 lines long and Levi "sings" for 40 seconds. Sometimes they reuse the chorus of a real hit. Sometimes they mention the coworker by full name in a mean way. And nothing is saved, so "sing it again" produces a different song.

## 5. When it fails at runtime
| | |
|---|---|
| **Blast radius** | The hook moment in one call. |
| **Detection** | LLM error/timeout (> 3 s); validator rejects twice. |
| **Recovery** | First rejection → regenerate with the rejection reason. Second → fall back to a **T0 fragment**: one sung line riffing the caller's most distinctive word, which goes through a lighter validator. Levi plays it as a bit: *"Okay, I've only got one line so far, but it's a good one…"* The moment is still delivered. |
| **TTR target** | ≤ 4 s worst case from request to singing. |
| **Owner** | Lane B |

## 6. Interface contract
```python
def write_hook(slots: StorySlots, genre: GenrePack, structure_id: str, vibe: VibeLevel) -> Hook | Rejection
def validate(lines: list[str], ctx) -> list[Violation]
#  rules: 2–4 lines; ≤ 10 syllables/line ±2; rhyme scheme from structure; mentions ≥1 caller detail;
#         no blocked 5-grams (salted-hash popular-chorus list); no artist/brand names; no real third-party full names
#         in negative framing; vibe cap; profanity filter
def to_composition_plan(hook: Hook, genre: GenrePack, persona_singing: list[str]) -> dict   # T2 only
```
The `composition_plan` follows the ElevenLabs chunk format (`text`, `duration_ms`, `positive_styles`, `negative_styles`) ([guide](https://elevenlabs.io/docs/eleven-api/guides/how-to/music/composition-plans)), with the hook as the chorus chunk.
- **Emits:** `hook.requested`, `hook.rejected{violations}`, `hook.saved{hook_id}`, `moment{kind: hook|fragment}`.

## 7. Owner + definition of done
**Lane B** (Lane A owns genre packs and lyric rules). Done when: validator unit tests cover every rule; 20 generated hooks from fixture stories pass a blind team review with ≥ 80% rated "would play this on the phone"; the fallback-to-fragment path is tested.
