# Voice entry & webhook

> **Status: partly built.** `POST /voice` checks the Twilio signature, applies the kill switch and call limits, and returns TwiML (`levi/server.py`). A closed line gets a busy signal, not an in-character message.

## 1. Purpose
Answers incoming calls on our Twilio number, checks the request is genuine and allowed, and returns TwiML that connects the call to Conversation Relay. Otherwise it returns a polite "studio's closed."

## 2. In plain words
It's the **bouncer at the studio door**. When the phone rings, Twilio asks our server "what should I do with this call?" The bouncer checks the call really came from Twilio, that this number isn't calling 50 times an hour, and that the studio is open. Then it opens the door to Levi.

## 3. Why it exists
- It is the *only* entry point to everything else, so every fraud and cost control has to live here or nowhere ([Twilio anti-fraud guide](https://www.twilio.com/docs/usage/anti-fraud-developer-guide)).
- It picks a **personalised opener** before the WebSocket even opens, which saves a full LLM round-trip at pickup. That helps the *Design* and *Technological Implementation* scores, because the first second of a call sets the impression.

## 4. If it didn't exist
Say we pointed the number at a static TwiML Bin. Then someone finds the number and runs an auto-dialer overnight. Each call opens a Conversation Relay session at $0.07/min, nothing rate-limits it, and by morning the $25 is gone. The judges then hear "this number is not in service" on Feb 5.

## 5. When it fails at runtime
| | |
|---|---|
| **Blast radius** | Total: no calls connect. |
| **Detection** | Twilio debugger error 11200 (webhook unreachable / HTTP error); `/health` external check; event log shows no `call.start` while Twilio shows calls. |
| **Recovery** | 1) Twilio's **fallback URL** on the number points to a static TwiML Bin that plays a 10-second in-character "Levi's mic is down, call back in a few minutes" and hangs up (cheap, no CR). 2) Restart the app / re-point the webhook (`make twilio-point`). |
| **TTR target** | Fallback is instant; full recovery ≤ 5 min in dev, ≤ 10 min during judging. |
| **Owner** | Lane D |

## 6. Interface contract
- **Input:** `POST /voice` (form-encoded Twilio params: `CallSid`, `From`, `To`, …) with an `X-Twilio-Signature` header.
- **Checks, in order:** signature valid → `KILL_SWITCH` off → per-number rate limit (`MAX_CALLS_PER_NUMBER_PER_DAY`) → global concurrent-call limit (3).
- **Output:** TwiML:
  ```xml
  <Response>
    <Connect action="{PUBLIC_BASE_URL}/voice/after">
      <ConversationRelay url="wss://{host}/ws" ttsProvider="ElevenLabs" voice="{TTS_VOICE}"
                         welcomeGreeting="{opener}" interruptible="any" applicationReconnect="true">
        <Parameter name="opener_id" value="{id}"/>
      </ConversationRelay>
    </Connect>
  </Response>
  ```
  (Attribute names are verified against the [noun reference](https://www.twilio.com/docs/voice/twiml/connect/conversationrelay) in spike S0. `applicationReconnect` is documented in [WebSocket messages](https://www.twilio.com/docs/voice/conversationrelay/websocket-messages#automatic-reconnection).)
- **`POST /voice/after`:** the `<Connect action>` callback. It logs the end reason and returns `<Hangup/>`.
- **Emits:** `call.admitted`, `call.rejected{reason}`.

## 7. Owner + definition of done
**Lane D.** Done when: an invalid signature gets a 403 (unit test); the rate limit blocks the 7th call of the day from one number (unit test); the kill switch returns closed-studio TwiML; the fallback URL is configured on the number; a live call connects in ≤ 2 s from ring to opener.
