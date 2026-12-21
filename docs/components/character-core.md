# Character core

> **Status: not built.** The prototype loads one file, `personas/levi.yaml`, with no stage-direction compiler. The folder-based kit is a draft.

## 1. Purpose
Loads and validates the [persona kit](../concept/persona-kit.md), then compiles a small, turn-specific **stage direction** from the kit, caller memory, the current scene, and the variety engine's picks.

## 2. In plain words
It's the **script supervisor**. Before each line, it hands the actor a card: "You're Levi. Tonight it's raining. You're in the follow-up scene. You may mention exactly these two things about yourself. The caller's name is Sam; last time Sam mentioned a double shift. Don't say 'the ON AIR light' again, you said it last time."

## 3. Why it exists
- It **grounds** the character: the LLM only sees the facts it's allowed to use, which is how "never invent facts" becomes enforceable rather than hopeful.
- It is what makes the persona **pluggable**: swap the kit and the same engine runs a different character ([Innovation](https://twilio.devpost.com/rules): a reusable character platform, not a one-off prompt).

## 4. If it didn't exist
Levi is one 3,000-word system prompt holding all 40 lore items. On call two he tells the same story twice, mentions his "sister in Seattle" (invented, since it's not in the lore), and drops a February storyline beat in December. Latency also creeps up from the giant prompt.

## 5. When it fails at runtime
| | |
|---|---|
| **Blast radius** | Kit load failure: total (the app won't start). Compile failure: one turn. |
| **Detection** | Schema validation at startup (fails fast in CI, never in prod); compile exceptions in the event log. |
| **Recovery** | Startup: refuse to boot with an invalid kit. CI catches it, and deploys pin the last good kit. Per-turn compile error: fall back to the **minimal stage direction** (identity + style rules + scene goal, no lore or memory), which still sounds like Levi. |
| **TTR target** | Per-turn fallback is instant. |
| **Owner** | Lane A (content), Lane B (compiler) |

## 6. Interface contract
```python
def load_kit(persona_id: str, mode: str) -> Kit            # validates + merges modes/*.yaml overlay
def stage_direction(kit: Kit, scene: Scene, profile: CallerProfile | None,
                    picks: VarietyPicks, story: list[Beat], turn_ctx: TurnCtx) -> StageDirection
```
A `StageDirection` holds `identity`, `style_rules`, `vibe_level`, `scene_goal`, `allowed_self_facts` (≤ 2), `caller_snippets` (≤ 3 facts + 1 open loop + last summary), `avoid_phrases`, `audio_tag_palette`, and `max_sentences`. It renders to a prompt of **≤ 1,200 tokens**.

## 7. Owner + definition of done
**Lanes A + B.** Done when: the kit validates in CI; snapshot tests show the stage direction for 6 representative situations; the token-budget test passes; a second toy persona (`personas/_example/`) boots with zero code changes.
