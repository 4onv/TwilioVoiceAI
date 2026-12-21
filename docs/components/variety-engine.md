# Variety engine

> **Status: not built.** The director rotates between two openers. There are no seen-item windows.

## 1. Purpose
Picks, per caller and per call, which openers, flavors, lore, bits, sign-offs, and song structures Levi uses, so that nothing repeats inside the [no-repeat windows](../concept/variety.md).

## 2. In plain words
It's the **DJ who remembers what they played for you last week**. It keeps a list of what each regular has already heard and always reaches for something they haven't.

## 3. Why it exists
- The team asked for a character that can be played "multiple times without exhausting." Callback-worthiness is the *Potential Impact* criterion ("people want to call back").
- LLMs left alone repeat favorite phrases. Freshness has to be decided **before** generation, in code.

## 4. If it didn't exist
See [the Dana story](../concept/variety.md#what-breaks-without-it): four nights, the same opener every time, and a lost caller.

## 5. When it fails at runtime
| | |
|---|---|
| **Blast radius** | Freshness for one call. The call itself still works. |
| **Detection** | Exception in the picker; the **repeat-rate metric** in the event log goes above 10%. |
| **Recovery** | Exception → pick uniformly at random from the stage-allowed pool (seeded by `callSid`). A pool exhausted for a caller (e.g., all lore told) → switch to "deep cut" behavior: Levi asks the *caller* for a story instead, and Lane A gets an alert to write more lore. |
| **TTR target** | Instant (in-call); content refill at the next weekly review. |
| **Owner** | Lane A |

## 6. Interface contract
```python
def pick(kit: Kit, profile: CallerProfile | None, scene: Scene, seed: str) -> VarietyPicks
# VarietyPicks: opener_id, flavor_id, lore_ids (≤2), bit_id | None, signoff_id, structure_id, avoid_phrases
def mark_seen(profile, picks_used: list[str]) -> None   # written via MemoryPort
```
- **Emits:** `variety.pick{ids}`, `variety.pool_exhausted{kind}`.

## 7. Owner + definition of done
**Lane A** (rules and windows), with Lane B code review. Done when: property tests show no id repeats inside its window across 50 simulated calls; the "loyal caller" transcript (8 calls) has a repeat rate < 10%; the deep-cut fallback is tested.
