# Session gateway

> **Status: partly built.** `/ws` and `/state` are in `levi/server.py`. The reconnect window is 12 seconds, held in memory only. See [Built today vs target](../api/index.md#built-today-vs-target).

## 1. Purpose
Our end of the Conversation Relay WebSocket. It owns one `Session` per call, turns incoming messages into director events, streams Levi's tokens out, and survives connection drops.

## 2. In plain words
It's the **switchboard operator**. It keeps the line open, passes messages between Twilio and the brain, and if the line crackles and drops, it picks up the reconnect and hands the brain the same notebook it had before.

## 3. Why it exists
- Streaming tokens as soon as they're ready is the biggest latency lever on our side ([CR recommends it](https://www.twilio.com/docs/voice/conversationrelay/websocket-messages#text-tokens-message)), and latency is a scored criterion.
- It isolates the director from protocol details. The director never sees JSON, so it can be tested in the sim harness with a fake gateway.

## 4. If it didn't exist
If message handling lived inside the director, the sim harness would need a fake Twilio. Then a Wi-Fi blip on the hosting box drops the socket in the middle of a hook during a judge's call: the call fails and the hook is lost. The judge writes "connection dropped" in their notes.

## 5. When it fails at runtime
| | |
|---|---|
| **Blast radius** | One call (exceptions are caught per session). |
| **Detection** | Socket close without `END`; `setup.connectionType == "reconnect"` ([docs](https://www.twilio.com/docs/voice/conversationrelay/websocket-messages#automatic-reconnection)); exception counter in the event log. |
| **Recovery** | With `applicationReconnect="true"`, Twilio reopens the socket and replays buffered events (up to 500 / 10 s). The gateway looks up the `Session` by `callSid` in an in-memory map (TTL 60 s), falls back to rebuilding it from memory + event log, and the director resumes with a recovery line: *"[laughs] Sorry, Tempo stepped on a cable. Where were we… right, …"* |
| **TTR target** | ≤ 3 s from reconnect to Levi speaking. |
| **Owner** | Lane B |

## 6. Interface contract
```python
class Session:          # one per callSid
    call_sid: str
    caller_hash: str
    history: list[Turn]  # truncated on interrupt
    scene: Scene
    started_at: float

# CR message  -> director event
setup      -> director.start(session) | director.resume(session)
prompt     -> director.on_caller_turn(text)             # only when last == True
interrupt  -> llm.cancel(); director.on_interrupt(heard_prefix)
dtmf       -> director.on_dtmf(digit)                   # "0" = skip/goodbye shortcut
error      -> director.on_error(code, description)

# director output -> CR message
Say(text, interruptible=True) -> streamed `text` tokens, flushed per clause
Play(url, interruptible=True) -> `play`
End(reason)                   -> `end{handoffData}`
```
- **Emits:** `ws.open`, `ws.reconnect{attempt}`, `ws.close{code}`, `turn.out.first_token_ms`.

## 7. Owner + definition of done
**Lane B.** Done when: a recorded-fixture test replays a full call; a reconnect test (kill the socket mid-turn) resumes with the same scene and history; every outgoing message is schema-validated; p50 first-token-to-CR ≤ 150 ms in the sim.
