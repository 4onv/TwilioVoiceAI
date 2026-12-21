# Cost guard & kill switch

> **Status: partly built.** The kill switch, per-number daily limit, concurrent-call limit and call caps exist. Usage triggers and budget alerts do not.

## 1. Purpose
Keeps spending inside the [cost model](../cost/model.md): call duration caps, per-number and global limits, music caps, Twilio usage-trigger webhooks, and a kill switch that closes the studio without code changes.

## 2. In plain words
It's the **studio manager with the budget sheet**. They watch the meter. They cut long sessions short, turn away someone calling every five minutes, and if money gets tight they put up the "closed" sign.

## 3. Why it exists
- The $25 has to last 6 weeks of development **plus** the Feb 4–16 judging window.
- Voice demo numbers attract fraudulent traffic. Twilio has a [case study](https://www.twilio.com/en-us/blog/developers/best-practices/secure-voice-agent-demos) about exactly this.

## 4. If it didn't exist
A bot finds the number on the public Devpost page on Feb 1 and calls it in a loop. Each call runs until Twilio's own limits, and the balance hits $0 on Feb 3. On Feb 4, the first judge hears nothing. The project is scored on its video alone, with a broken phone number in the write-up.

## 5. When it fails at runtime
| | |
|---|---|
| **Blast radius** | Budget, and with it every future call. |
| **Detection** | Usage-trigger webhook not received when expected (daily balance poll compares); balance falls faster than the forecast. |
| **Recovery** | Manual kill switch: set `KILL_SWITCH=true` (env var + restart) **or** re-point the number's webhook to the static "studio closed" TwiML Bin in the Console (works even if our server is down). |
| **TTR target** | ≤ 5 min to stop spend once noticed. |
| **Owner** | Lane D |

## 6. Interface contract
- **In-call caps:** `CALL_SOFT_CAP_SECONDS` (360) → director `WIND_DOWN`; `CALL_HARD_CAP_SECONDS` (480) → `END`. The prototype defaults to 240 and 300.
- **Admission:** ≤ `MAX_CALLS_PER_NUMBER_PER_DAY` (6) per caller hash; ≤ 3 concurrent calls; deny anonymous/blocked caller IDs during judging if abuse appears (switch).
- **Music:** ≤ `MAX_TRACKS_PER_CALLER_PER_DAY` (1), ≤ `MAX_TRACKS_PER_DAY_GLOBAL` (3).
- **Usage triggers** ([API](https://www.twilio.com/docs/usage/api/usage-trigger)) → `POST /usage-hook` (signature-validated) at the thresholds in the [cost model](../cost/model.md#usage-triggers-and-kill-switch). The final threshold flips the kill switch automatically.
- **Twilio account hardening:** disable outbound calling to all international geographies (Voice Geo Permissions); inbound only; no SMS. Per the [anti-fraud guide](https://www.twilio.com/docs/usage/anti-fraud-developer-guide).
- **Emits:** `cost.call_seconds`, `cost.trigger{threshold}`, `cost.kill_switch{on|off, reason}`.

## 7. Owner + definition of done
**Lane D.** Done when: caps are unit-tested; triggers are created via a script (`make twilio-triggers`) and tested with a low test threshold; kill switch on/off is rehearsed once with a stopwatch (≤ 5 min); geo permissions are screenshotted in the team folder.
