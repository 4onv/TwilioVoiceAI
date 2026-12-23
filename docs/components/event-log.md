# Event log & transcripts

> **Status: not built.** Only the `/state` feed and server log lines exist. See the [WebSocket reference](../api/websocket.md).

## 1. Purpose
Records every meaningful event of every call (turns, timings, scenes, guard verdicts, tool calls, errors, cost) as structured JSON lines, plus a readable transcript per call.

## 2. In plain words
It's the **flight recorder**. When a call goes strangely, we don't guess. We replay exactly what was heard, what Levi decided, and how long each step took.

## 3. Why it exists
- **Feedback-driven modeling** (priority 4) is impossible without evidence. Every prompt or persona change has to point at recorded calls ([Feedback loop](../feedback/loop.md)).
- It produces the latency and recovery numbers we'll cite in the write-up and video. Judges reward measured claims.

## 4. If it didn't exist
In week 4, a teammate says "Levi feels slower lately." Nobody can say whether it's the LLM, the new guard, or ngrok. Three people tweak three things, and it gets worse. Separately, a judge-call-like failure happens in dogfooding and nobody can reproduce it.

## 5. When it fails at runtime
| | |
|---|---|
| **Blast radius** | Observability only. Calls must never fail because logging failed. |
| **Detection** | Log writer exceptions (counted in-process); gaps in `call.start`/`call.end` pairs. |
| **Recovery** | The writer is fire-and-forget with a bounded queue; on error, drop events and increment `log.dropped`. Never block a turn. |
| **TTR target** | n/a (the call is unaffected). |
| **Owner** | Lane C |

## 6. Interface contract
Each line in `logs/events.jsonl`:
```json
{"ts": "2027-01-08T03:12:44.120Z", "call_sid": "CA…", "caller_hash": "h_9f2…", "persona": "levi",
 "kit_version": "a1b2c3", "prompt_version": "sd-v14", "llm_model": "…", "scene": "HANG",
 "type": "turn.in", "data": {"text": "…", "last": true, "lang": "en-US"}}
```
Event types: `call.admitted|rejected|start|end`, `ws.*`, `turn.in`, `turn.out{text, tags, first_token_ms, total_ms}`, `interrupt{heard_prefix, ms}`, `scene.enter|exit`, `tool.*`, `guard.verdict`, `moment`, `memory.write`, `hook.*`, `track.*`, `llm.*`, `error{where, code}`, `cost.*`, `win_condition_met`.
- **Transcripts:** `make transcript CALL=CA…` renders a readable call script from events. Caller text is kept, phone numbers never are, and transcripts are deleted with `forget()`.

## 7. Owner + definition of done
**Lane C.** Done when: every component's "emits" list is implemented; `make report` prints the [metrics](../feedback/loop.md#3-metrics) for the last N calls; a load test shows logging adds < 5 ms per turn.
