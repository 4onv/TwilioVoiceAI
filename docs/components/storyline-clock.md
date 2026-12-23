# Storyline clock

> **Status: not built.** No dated storyline is loaded.

## 1. Purpose
Returns the beats of Levi's own story that are "current" for today's real date, from `storyline.yaml`, so that his life moves forward between calls.

## 2. In plain words
It's **the calendar on the studio wall**. If you call in December, he's stuck on a song. If you call in February, it's the week of his listening party. Your friend has news because time has passed for him too.

## 3. Why it exists
- "Gets better over time" is called out in the Track 2 brief ([resources](https://twilio.devpost.com/resources)). A living storyline is the cheapest way to give a character a life.
- **Judges call during Feb 4–16** ([rules](https://twilio.devpost.com/rules)). We author a beat for exactly that window, so judges hear something timely ("this week is my listening party, want to be my first listener?").

## 4. If it didn't exist
Levi says "I'm working on my EP" on every call, forever. Or worse, the LLM improvises progress ("my EP just went platinum!"). That's an invented fact, and it contradicts the next call.

## 5. When it fails at runtime
| | |
|---|---|
| **Blast radius** | Story beats for one call. |
| **Detection** | No beat matches today (a gap in the authored windows). CI checks coverage from Dec 14 to Feb 28. |
| **Recovery** | No beat → use the evergreen beat ("still chipping away at the EP"). Clock or timezone confusion → use the server date in `America/New_York`. |
| **TTR target** | Instant. |
| **Owner** | Lane A |

## 6. Interface contract
```python
def current_beats(kit: Kit, today: date, stage: Stage) -> list[Beat]   # ordered by priority
# Beat: id, window(start,end), stage_min, text_for_director, may_ask_caller (question hook)
```
- **Emits:** `story.beat_told{id}` (recorded as seen, per caller).

## 7. Owner + definition of done
**Lane A.** Done when: CI coverage shows no date gaps through Feb 28, 2027; each window has ≥ 2 beats; the Feb 4–16 judging beat is reviewed by all four teammates.
