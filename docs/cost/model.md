# Cost model

**Why you should care:** the $25 Twilio credit has to cover **six weeks of development plus the Feb 4–16 judging window** ([rules](https://twilio.devpost.com/rules)). If it runs out on Feb 3, judges hear a dead line and we are scored on the video alone. Everything here is built into the system ([Cost guard](../components/cost-guard.md)), not left as advice.

!!! newhere "New here? Where the money goes"
    Twilio charges **per minute while a call is connected** (with Conversation Relay on top) plus **a monthly fee for the phone number**. Text simulation costs nothing on Twilio, which is why we rehearse in text first.

## Unit prices (verified 2026-12-14)

| Item | Price | Source |
|---|---|---|
| Conversation Relay | $0.07 / min | [Twilio conversational AI pricing](https://www.twilio.com/en-us/products/conversational-ai/pricing) |
| Inbound call, US local number | $0.0085 / min | [US voice pricing](https://www.twilio.com/en-us/voice/pricing/us) |
| US local number | $1.15 / month | [Twilio pricing](https://www.twilio.com/en-us/pricing) |
| **Phone call to Levi** | **≈ $0.0785 / min** | sum of the above |
| Browser call to Levi | ≈ $0.07 / min + Voice SDK client minutes | **Assumption:** client-minute price to be confirmed by Lane D |
| ElevenLabs Music (paid profile only) | $0.15 / min of generated audio; Starter plan $6/mo ($1 first month), 30k credits | [API pricing](https://elevenlabs.io/pricing/api), [plans](https://elevenlabs.io/pricing) |

!!! warning "Assumptions"
    - TTS/STT through Conversation Relay (including ElevenLabs voices) is included in the $0.07/min. Lane D confirms in the Console billing after the first test calls.
    - Calls are billed per started minute, so a 61-second call counts as 2 minutes. We plan with rounding.
    - **A3:** redeemed promo credit stays usable after the code's Jan 25 expiry ([brief](../brief.md#open-questions-and-assumptions-max-5)). If not, judging needs a personal top-up of about $5.

## How the $25 is split

| Bucket | Amount | ≈ Minutes | Notes |
|---|---|---|---|
| Phone number, Dec–Feb (3 months) | $3.45 | — | One shared number for dev, demo, and judging |
| Development live calls (spikes, browser tests) | $8.00 | ~100 | Only after the sim suite passes ([testing ladder](../architecture/local-topology.md#the-testing-ladder-cheapest-rung-first)) |
| Weekly team dogfood (5 Saturdays × 4 people × 3 min) | $4.71 | 60 | [Rituals](../team/rituals.md) |
| Demo video recording (takes + retakes) | $2.00 | ~25 | Jan 20–22 |
| **Judging reserve** (Feb 4–16) | $4.00 | ~50 | About 15 judge calls × 3 min, plus monitoring calls |
| **Margin** | **$2.84** | ~35 | Never planned against |
| **Total** | **$25.00** | | |

## Usage triggers and kill switch

Created with `make twilio-triggers` ([Usage Triggers API](https://www.twilio.com/docs/usage/api/usage-trigger)) on **total account usage**, posting to `/usage-hook`:

| Total spend reaches | Action |
|---|---|
| **$10** | Info alert to the team channel. Check pace against the weekly plan below. |
| **$15** | Dev live calls need Lane D's OK. Sim-only iteration by default. |
| **$18.50** | Dev live calls stop. Only dogfood, demo recording, and judging. |
| **$23.50** | **Automatic kill switch**: the webhook returns "studio closed" TwiML with no Conversation Relay session. Lane D decides on a top-up. |

**Planned pace (cumulative, including the number):** Dec 20 ≈ $3 · Jan 3 ≈ $7 · Jan 10 ≈ $11 · Jan 17 ≈ $15 · Jan 24 ≈ $18 · Feb 16 ≈ $22.

**Kill-switch behavior:** both the automatic one ($23.50) and the manual one (`KILL_SWITCH=true`, or re-pointing the number to the TwiML Bin in the Console) answer with a 5-second in-character message and hang up. An inbound call that plays only a short TwiML message costs about one minute of inbound voice ($0.0085), not Conversation Relay.

## Other per-call controls

- **Duration:** soft cap 6 min (Levi winds down), hard cap 8 min (`end`). The prototype defaults to 4 and 5 min.
- **Admission:** ≤ 6 calls per number per day; ≤ 3 concurrent calls.
- **Webhook validation:** every `/voice`, `/usage-hook`, and `/ws` request is signature-checked.
- **Anti-fraud** ([guide](https://www.twilio.com/docs/usage/anti-fraud-developer-guide), [case study](https://www.twilio.com/en-us/blog/developers/best-practices/secure-voice-agent-demos)): inbound-only usage; outbound geo permissions disabled; no SMS; anonymous-caller block ready to flip; daily log review during judging.

## Non-Twilio costs

| Item | `free` profile | `paid` profile (≤ $30 total) |
|---|---|---|
| LLM dev rung | $0 (free tier; **assumption** on limits, see S3) | $0 |
| LLM demo rung | $0 if the free tier suffices | ≤ $5 (hard cap set in provider console) |
| ElevenLabs Music | — | $1 (Dec) + $6 (Jan) + $6 (Feb) = $13 |
| Hosting, Jan 20 – Feb 19 | $0 only with an always-free VM (**assumption**, S4) | ≤ $6 (small VPS, 1 month) |
| **Total** | **$0** | **≈ $24** |

**Per-call LLM estimate:** ~15 turns × ~1.5k input tokens + ~1k output tokens ≈ 25k tokens/call. Small-model prices are typically a fraction of a cent to a few cents per call; spike S3 records real numbers.

**Music credits:** about 900 credits per generated minute ([plan FAQ](https://elevenlabs.io/pricing)), so a 45-s track is about 675 credits, and Starter's 30k credits give about 40 tracks a month. The caps (1/caller/day, 3/day global) plus the T1 fallback keep this safe.

## Post-demo cleanup checklist

Run after winners are announced (**Feb 19, 2027**), or immediately if we withdraw:

- [ ] Set `KILL_SWITCH=true`, then point the number at the closed-studio TwiML Bin.
- [ ] Delete usage triggers; export the final usage report.
- [ ] **Release the phone number** (Console → Phone Numbers → Release).
- [ ] Delete the TwiML App and API keys; rotate the Auth Token.
- [ ] Shut down the demo host; delete the disk snapshot after the backup is verified.
- [ ] Cancel the ElevenLabs plan (paid profile); revoke its API key.
- [ ] Revoke LLM API keys; confirm the spending caps.
- [ ] Delete caller data: `make memory-purge` (all profiles, audio, transcripts). Keep only anonymised metrics.
- [ ] Remove the ngrok auth token from team laptops (optional).
