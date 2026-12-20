# HTTP endpoints

Source: `levi/server.py`. For the two sockets, see the [WebSocket protocol](websocket.md).

## `GET /health`

Needs no authentication. With the default settings it returns:

```json
{ "status": "ok", "voice_enabled": false, "profile": "fake" }
```

| Field | Meaning |
|---|---|
| `status` | Always `"ok"` while the server is running |
| `voice_enabled` | `true` when `KILL_SWITCH=false` |
| `profile` | The active `LLM_PROFILE`: `fake`, `dev` or `demo` |

## `POST /voice`

Twilio calls this when the phone rings. Set it as the number's incoming voice webhook.

**Request:** a signed form. The server uses two fields:

| Field | Required | Use |
|---|---|---|
| `CallSid` | Yes | Identifies the call |
| `From` | No | Identifies the caller. If it is missing or is not an E.164 number, nothing can be saved, and all such callers share one daily limit. |

**Response when the call is accepted:** `200` with TwiML.

```xml
<Response>
  <Connect action="https://YOUR-HOST/voice/after" method="POST">
    <ConversationRelay url="wss://YOUR-HOST/ws" interruptible="any"
                       dtmfDetection="true" applicationReconnect="true"
                       reportInputDuringAgentSpeech="any" events="speaker-events">
      <Parameter name="ticket" value="RANDOM-TICKET"/>
    </ConversationRelay>
  </Connect>
</Response>
```

If `TTS_VOICE` is set, `ConversationRelay` also gets `ttsProvider="ElevenLabs"` and
`voice="…"`. The TwiML has no greeting: Levi speaks first over `/ws`.

**Response when the call is refused:** `200` with a busy signal.

```xml
<Response><Reject reason="busy"/></Response>
```

### Limits

| A call is refused when | Setting | Default |
|---|---|---|
| Voice is off | `KILL_SWITCH` | `true` |
| Too many calls are active | `MAX_CONCURRENT_CALLS` | 3 |
| The caller has used up today's calls | `MAX_CALLS_PER_NUMBER_PER_DAY` | 6 |

- Daily counts are kept in memory. They reset when the server's date changes or it restarts.
- If Twilio repeats the webhook for an active `CallSid`, it gets the same ticket and the call
  is not counted twice. The kill switch still applies.
- An accepted call that never opens `/ws` expires after 30 seconds.

Call length limits are applied [during the call](websocket.md#timers).

## `POST /voice/after`

Twilio calls this when the relay session ends. The request is signed and needs `CallSid`. The
server forgets the call, tells `/state` listeners it has `ended`, and returns:

```xml
<Response><Hangup/></Response>
```

It returns the same response for a `CallSid` it does not know.

## Errors

Both `POST` routes check the request in this order:

| Condition | Status |
|---|---|
| `TWILIO_AUTH_TOKEN` is empty | `403` |
| The URL has a query string | `403` |
| `X-Twilio-Signature` does not match | `403` |
| The signature is valid but `CallSid` is missing | `400` |

The signature covers `PUBLIC_BASE_URL` plus the path, and all form fields. A `403` on real
Twilio traffic usually means `PUBLIC_BASE_URL` differs from the address Twilio uses.

## Try it without Twilio

Start a server with throwaway values. This makes no phone call and costs nothing.

```bash
KILL_SWITCH=false PUBLIC_BASE_URL=https://levi.example \
TWILIO_AUTH_TOKEN=local-test MEMORY_SECRET=local-test-secret-of-32-characters \
DATABASE=:memory: make dev
```

In a second terminal, send a signed request:

```bash
uv run python - <<'PY'
import httpx
from twilio.request_validator import RequestValidator

form = {"CallSid": "CA-local", "From": "+15005550006"}
signature = RequestValidator("local-test").compute_signature("https://levi.example/voice", form)
reply = httpx.post("http://127.0.0.1:8080/voice", data=form, headers={"X-Twilio-Signature": signature})
print(reply.status_code, reply.text)
PY
```

It prints `200` and the TwiML above.
