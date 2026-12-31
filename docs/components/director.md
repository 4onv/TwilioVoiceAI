# Conversation director

> **Status: partly built.** `levi/director.py` has six scenes and rule-ordered intents. `levi/show.py` handles open mic choices within those scenes. `HOOK`, `REPLAY` and `TRACK` do not exist. See the [Modules reference](../api/modules.md#director).

## 1. Purpose
The state machine that runs a call. It picks the scene and the goal of each turn, approves or rejects the LLM's proposed actions, enforces time caps, and guarantees the [win condition](../architecture/state-machine.md#win-condition).

## 2. In plain words
It's the **film director**. The actor (the LLM) improvises the lines, but the director decides "this scene is the reunion, hit the follow-up, then cut to the song." The actor can suggest ("what if I sing here?"), and the director says yes or no.

## 3. Why it exists
- It makes a free-form character call **reliable**: returning callers always get their follow-up, every call ends in a moment, calls wrap up before the cost cap. That is the *Design* criterion's "complete and coherent" experience.
- It is the architectural line that keeps the LLM from inventing facts or deciding policy (invariant 1, [overview](../architecture/overview.md#invariants)).

## 4. If it didn't exist
"Just let the LLM handle it." On a judge's second call, the LLM forgets to mention the first call: memory was in the prompt, but buried. Then it offers a song, waits, offers another song, and chats for nine minutes. The call hits Twilio limits mid-sentence. Meanwhile a jailbreak gets it to promise to "text you the MP3," which it can't do.

## 5. When it fails at runtime
| | |
|---|---|
| **Blast radius** | One call. |
| **Detection** | Exception in a transition; a scene stuck > 3 turns without its goal progressing (watchdog); `win_condition_met=false` at `END`. |
| **Recovery** | Any exception → the `ERROR` interrupt says an in-voice recovery line, and the director **resets to `HANG`**, which is always safe. A stuck scene → force the next scene. Win condition missing at `WIND_DOWN` → the steering rules ([state machine](../architecture/state-machine.md#win-condition)). |
| **TTR target** | ≤ 1 turn. |
| **Owner** | Lane B |

## 6. Interface contract
```python
class Director:
    def start(self, s: Session) -> list[Action]
    def resume(self, s: Session) -> list[Action]
    def on_caller_turn(self, s: Session, text: str) -> list[Action]
    def on_interrupt(self, s: Session, heard_prefix: str) -> list[Action]
    def on_tick(self, s: Session, now: float) -> list[Action]       # silence + caps, every 1 s
    def on_tool_proposal(self, s: Session, call: ToolCall) -> ToolResult  # approve/deny
# Action = Say | Play | End | WriteMemory | StartHook | StartTrack
```
- **Consumes:** intents (from the classifier), guard verdicts, memory, hook/track results.
- **Emits:** `scene.enter{scene}`, `scene.exit`, `tool.proposed/approved/denied`, `moment{kind}`, `memory.write{kind}`, `win_condition_met{bool}`.
- **Pure-ish:** no network calls inside transitions, so every rule is unit-testable in milliseconds.

## 7. Owner + definition of done
**Lane B.** Done when: every row of the [transition table](../architecture/state-machine.md#transition-table) has a unit test; the `ERROR` path is tested by fault injection; the sim suite shows `win_condition_met ≥ 95%` on non-trivial calls; the watchdog is tested.
