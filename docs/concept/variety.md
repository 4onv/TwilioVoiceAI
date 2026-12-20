# Staying fresh call after call

**Why you should care:** the team asked that the character be playable *"multiple times without exhausting."* A character that repeats itself stops feeling alive at exactly the moment the caller starts to care, usually on call three. Freshness can't be left to LLM randomness. LLMs repeat favorite phrases, and they don't know what *this caller* has already heard. So freshness is **owned by code**: the [Variety engine](../components/variety-engine.md).

!!! newhere "New here? Seeded randomness"
    "Random" in code can be made **repeatable**. If you give the random generator a starting number (a *seed*), it produces the same sequence every time. We seed with the call id, so a bug report can be replayed exactly, while different calls still get different choices.

## What breaks without it

Here's the failure story. Dana calls Levi four nights in a row. Every call opens with *"Oh hey, the ON AIR light just came on!"* He tells the laundromat story on calls 2 and 4. He offers the rhyme duel every single time. On night four Dana says "you always say that" and hangs up, and the illusion that he's a friend with a life is gone for good.

## The seven freshness mechanisms

| # | Mechanism | How it works | Default numbers |
|---|---|---|---|
| 1 | **No-repeat window (per caller)** | Every line, flavor, bit, and structure has an id. Memory stores the ids this caller heard recently, and the engine excludes them. | Openers: last 5 calls. Sign-offs: last 4. Bits: last 3. Lore: **never repeats** unless the caller asks. |
| 2 | **Session flavor** | One "tonight in the Booth" mood per call (rainy night, power flicker, Tempo knocked the mic over, can't-sleep 3 AM, after-rehearsal high). It colors the opener and 1–2 asides. | 12 flavors; weighted by real local time of day if known |
| 3 | **Lore drip** | 1–2 *untold* lore items per call, stage-gated. Lore is finite on purpose, so each item feels like a reveal. | ~40 items ≈ 20+ calls of new lore |
| 4 | **Living storyline** | Beats change with the real date, so his life has news between calls ([Storyline clock](../components/storyline-clock.md)). | 6 windows Dec 14 → Feb 28, up to 3 beats each |
| 5 | **Stage-gated bits** | Mini-games unlock with the relationship ([bible](character-bible.md#relationship-stages-how-he-gets-better-over-time)). | 2 bits at `stranger`, 5 at `regular`, 7 at `friend` |
| 6 | **Structure rotation** | Hooks rotate through song structures and rhyme schemes from the [genre pack](persona-kit.md#genre-packs). | 2–4 structures per genre, each with its own rhyme scheme |
| 7 | **Callback memory** | The most personal freshness: Levi references something *you* said before. It is never the same twice because it comes from you. | ≥ 1 callback per returning call (win-condition helper) |

## Anti-patterns the engine also blocks

- **Catchphrase spam:** each signature move at most once per call.
- **Phrase echo:** the stage direction includes `avoid_phrases`, the 10 most frequent 3-word phrases from Levi's last 3 calls with this caller, so the LLM steers around its own ruts.
- **Bit fatigue:** if a caller declined a bit, it is suppressed for that caller for 5 calls.

## Measuring freshness

The [feedback loop](../feedback/loop.md#3-metrics) tracks **repeat rate**: the share of Levi's lines (by id) or 5-word phrases (by n-gram) that this caller heard in their previous 3 calls. Target: **< 10%**. A synthetic "loyal caller" transcript in the regression suite calls 8 times in a row and fails the build if the rate goes above that.
