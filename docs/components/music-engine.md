# Music engine (optional, T2)

> **Status: not built.** Music generation is deferred.

## 1. Purpose
Turns an approved hook into a produced track with music and vocals, behind a `MusicPort` with swappable adapters: `elevenlabs` (paid), `none` (free profile), and `cache` (replay).

## 2. In plain words
It's **the band you can hire for special occasions**. Most nights Levi sings with just his voice. When a caller really wants "the full version" and the budget allows it, he calls in the band, and the recording goes in the vault so it never has to be recorded twice.

## 3. Why it exists
- A produced track of *your* story is the biggest "wow" we can offer, and it's strong video material for the *Presentation* criterion.
- Behind a port, it stays **optional**: `BUDGET_PROFILE=free` disables it completely, and nothing else changes ([ADR-006](../adr/006-music-tiers.md)).

## 4. If it didn't exist
That's fine by design. Levi still sings T1 hooks. What we must avoid is the music API being called *directly* from the director. Then, in week 5, ElevenLabs deprecates `music_v1` (scheduled for 2027-01-31, [notice](https://elevenlabs.io/docs/api-reference/music/compose)) in the middle of judging, and the call path crashes instead of degrading.

## 5. When it fails at runtime
| | |
|---|---|
| **Blast radius** | The T2 moment for one call. |
| **Detection** | HTTP error/422; generation exceeds 45 s; ElevenLabs credit-exhausted error; cost guard cap reached. |
| **Recovery** | Levi keeps the moment alive in character: *"The band's stuck in traffic. Let me give you the stripped version instead"*, then sings the T1 hook. Generation continues in the background if it's still running; if it succeeds, the track is saved and offered on the next call (*"Guess what finally showed up?"*), which turns a failure into a callback. |
| **TTR target** | The caller is never left in silence > 8 s (wait lines are interleaved). |
| **Owner** | Lane B |

## 6. Interface contract
```python
class MusicPort(Protocol):
    async def compose(self, plan: dict, model_id: str, seed: int | None) -> TrackResult
# adapters: ElevenLabsMusic(model_id="music_v2_5"), NoMusic() -> raises Disabled, CachedMusic(store)
```
- **Request:** `POST /v1/music` with `composition_plan` and `model_id=music_v2_5`, total ≤ 45 s ([API](https://elevenlabs.io/docs/api-reference/music/compose)).
- **Output:** MP3 bytes, saved via the [audio store](audio-store.md), giving a `Track{url, duration_ms, model_id, seed, song_id}`.
- **Emits:** `track.requested`, `track.ready{ms}`, `track.failed{reason}`, `cost.music{seconds}`.

!!! warning "Assumption: generation latency"
    ElevenLabs does not publish generation time. Spike **S2** measures p50/p95 for 30 s and 45 s plans on `music_v2_5`. If p95 > 45 s, T2 becomes "delivered on your next call" only (generate after hang-up, play on return). That is still a strong callback moment.

## 7. Owner + definition of done
**Lane B.** Done when: the `none` adapter makes the whole system pass the suite with `BUDGET_PROFILE=free`; the ElevenLabs adapter has a recorded-response test; the timeout path produces a T1 fallback and a "delivered next call" flag; the spike S2 results are recorded in ADR-006.
