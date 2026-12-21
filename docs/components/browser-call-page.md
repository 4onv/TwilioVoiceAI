# Browser call page

> **Status: not built.** The Booth is a private status dashboard, not a call page. See [frontend integration](../guides/frontend.md).

## 1. Purpose
A single web page that calls Levi from the browser via the Twilio Voice JavaScript SDK, for cheaper team testing and as an alternative way in for judges.

## 2. In plain words
It's a **"Call Levi" button on a web page**. Your laptop's microphone becomes the phone.

## 3. Why it exists
- Twilio notes that browser calls "cost less than phone calls, and judges can use the same page" ([resources](https://twilio.devpost.com/resources); [tutorial](https://www.twilio.com/en-us/blog/developers/tutorials/product/voice-ai-conversationrelay-twilio-voice-sdk)).
- It gives judges a path that doesn't depend on their phone plan or their country.

!!! warning "Assumption: how much it saves"
    The browser path avoids the PSTN leg (about $0.0085/min inbound), but **Conversation Relay's $0.07/min still applies**. Savings per minute are small. The big saving is the text harness. Lane D confirms the Voice SDK client-minute price in week 1 and updates the [cost model](../cost/model.md).

## 4. If it didn't exist
Judges outside the US might pay international rates to call a US number, or skip testing entirely and judge from the video. Teammates test on their personal phones, which costs PSTN minutes and their own phone bills.

## 5. When it fails at runtime
| | |
|---|---|
| **Blast radius** | Browser path only; the phone number still works. |
| **Detection** | Token endpoint errors; SDK `error` events posted to `/client-log`. |
| **Recovery** | The page shows the phone number as a fallback ("Or call +1 …"). |
| **TTR target** | Instant (alternative path). |
| **Owner** | Lane D |

## 6. Interface contract
- `GET /call`: static page (the "Call Levi" button, mic permission prompt, a short "how to talk to Levi" hint).
- `POST /token`: returns a short-lived (10 min) Access Token with a Voice grant for `TWILIO_TWIML_APP_SID`. Rate-limited per IP and protected by a simple shared passphrase during judging (provided in the submission's testing instructions, as the [rules](https://twilio.devpost.com/rules) allow).
- The TwiML App's voice URL is the **same `/voice` webhook**, so the call path is identical.

## 7. Owner + definition of done
**Lane D.** Done when: a call from Chrome and Firefox connects; the token expires and is rate-limited; the passphrase gate works; the page links the phone number fallback.
