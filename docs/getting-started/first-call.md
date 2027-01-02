# First phone call

**Goal** — An adult tester calls the shared development number, opts in to saving an audition, calls back, then removes the note. Use a fictional name and a phone you control. Never include a real phone number, transcript, ticket, tunnel inspector link or key in a GitHub issue.

## 1. Rehearse without credentials

From the repository root, run the commands below in PowerShell or a Unix shell. The loopback test starts a temporary local server and a simulated caller. It checks signed requests and WebSocket messages. It cannot test the sound of the call.

```sh
uv sync --locked
uv run python -m tests.test_loopback
uv run pytest -q
uv run python -m levi.sim --caller rehearsal --db :memory:
```

The rehearsal prints a PASS line for each completed check. A failed check exits with an error. It uses temporary storage and never calls Twilio or Gemini. Treat all phone results as **untested** until you hear the real call.

In the simulator, try “Hi, I'm Avery”, “My audition is tomorrow”, “Yes, please”, then `/call`. Levi should ask Avery about the audition. Say “I got the part”, then “Forget me”. Use `/call` again to check for a fresh greeting. Type `/quit` to exit.

## 2. Get the shared line ready

- Confirm the account has been upgraded. [Twilio trials block ConversationRelay](https://www.twilio.com/docs/usage/trials/try-out-voice), even for a verified caller. Ask the owner to verify [onboarding](https://www.twilio.com/docs/voice/conversationrelay/onboarding), the AI/ML addendum, a voice-capable number and available credit. Agree on a test window and spending limit.
- Record the current incoming voice handler, URL and HTTP method **privately** so you can restore them. Leave them unchanged during rehearsal.
- Use the team's trusted HTTPS host with WebSocket upgrades. For temporary development, run `ngrok http 8080 --inspect=false` with your authenticated CLI. Keep the tunnel terminal open, disable payload inspection and use the new HTTPS origin every time it changes.
- Create a local `.env` from `.env.example` only if you don't already have one. Use `Copy-Item .env.example .env` in PowerShell or `cp .env.example .env` in a Unix shell. Keep the file private.

| Setting | First test |
| --- | --- |
| `PUBLIC_BASE_URL` | Your trusted HTTPS origin, without a path or trailing slash |
| `TWILIO_AUTH_TOKEN` | The auth token for the account or subaccount that owns the number |
| `MEMORY_SECRET` | A dedicated random secret of at least 32 characters. Keep it stable across redials |
| `KILL_SWITCH` | `false` for the test window |
| `LLM_PROFILE` | `fake` for the initial audio check |
| `TTS_VOICE` | Leave blank until the default voice works |

Generate a memory secret locally with `uv run python -c "import secrets; print(secrets.token_hex(32))"`. Store it in the private file. Do not paste it into chat.

## 3. Verify the route before dialing

These commands do not buy a number, call Twilio or change the incoming webhook.

```sh
uv run python -m levi.preflight
uv run uvicorn levi.server:create_app --factory --host 127.0.0.1 --port 8080 --workers 1 --ws websockets-sansio --no-access-log
```

In a second terminal, from the same directory, run the following command **only against your own trusted endpoint**. It sends signed synthetic requests, briefly uses one call slot and counts toward the anonymous caller limit. It uses scripted identity dialogue, even when Gemini is configured.

```sh
uv run python -m levi.preflight --public
```

A pass confirms that the server and this client agree on the signature, that HTTPS and WSS reach Levi, and that a synthetic interrupt and cleanup work. Twilio's credentials, number routing, audio and voice timing still need a real call.

## 4. Listen on the phone

With the owner's approval, set the shared number's incoming voice webhook to `POST https://YOUR-HOST/voice`. Keep the single server process running. Calls consume credit.

| Test | Pass condition |
| --- | --- |
| Call once and interrupt the greeting with “Are you human?” | A single greeting stops. Levi answers honestly, without a delayed second reply. |
| Say “Call me Avery”, then “I have an audition tomorrow” | Levi asks permission before saving. Wait for the end of the question, say “Yes, please”, then “Goodbye”. Listen for the full sign-off. |
| Redial from the same number | The opening mentions Avery and the audition. Say “It went badly” and listen for an appropriate response. |
| Say “Forget me”, hang up and redial | A fresh greeting contains neither detail. Press 0 to check the exit. |

## When something goes wrong

Once the basic call above works with `LLM_PROFILE=fake`, run these failure checks with one person on the phone and a second person watching the server log and The Booth. Use made-up names and stories, and record **pass** or **fail** for each row alongside approximate audible delay and any stale audio.

- Run The Booth with `BOOTH_MODE=live` and the matching `STATE_TOKEN` (default `demo` mode only plays synthetic scenarios and will not show real calls).
- The default limit allows **6 calls per number per server day** (`MAX_CALLS_PER_NUMBER_PER_DAY=6`). Budget your basic checks and redial tests accordingly so the 7th call is not rejected as busy.

| Scenario | Exact steps | What should happen | Automated test coverage |
| --- | --- | --- | --- |
| Interrupt Levi in the middle of a long reply | Ask “What are you working on?” (or let the greeting start). Speak over him mid-sentence with “Are you human?”. | Old audio stops cleanly. Levi answers honestly as a virtual artist with no delayed leftover words from the cut reply. `/state` moves to `listening` then `thinking` → `sent`. | `tests/test_gateway.py`: `test_reconnect_and_barge_in`, `test_slow_reply_is_dropped_after_a_new_turn_or_interrupt`, `test_playback_and_interrupt_state_transitions`; `tests/test_loopback.py`: `test_loopback` |
| Interrupt him twice in a row | Start a reply, cut in briefly (“Wait—”), then cut in a second time before he finishes recovering (“Who's Blue?”). | Both interrupted replies stop cleanly with no stacked or stale words. Levi answers only the last question (“Blue” is his husky) and `/state` settles cleanly on the final reply. | `tests/test_gateway.py`: `test_double_interrupt_in_a_row` |
| Interrupt the save question, then say “yes” | Say “Call me Avery, my audition is tomorrow”. As soon as Levi begins asking permission to save, speak over him, then say “Yes”. Hang up and redial from the same number. | Cutting off the save question cancels pending consent, so “Yes” saves nothing. The next call from the same number starts with a fresh greeting that mentions neither Avery nor the audition. | `tests/test_gateway.py`: `test_yes_before_the_question_is_played_saves_nothing`; `tests/test_loopback.py`: `test_loopback`; `tests/test_storage.py`: `test_withdraw_interrupted_save` |
| Stay silent | After Levi finishes speaking, stay quiet for ~15 seconds. Stay quiet for another ~15 seconds after his check-in. | After ~15 s of silence Levi checks in (“Hey, still with me? Take your time.”). After ~15 s more of silence he speaks the full sign-off, sends `end`, and closes the call (`/state` ends with `reason: signoff`). | `tests/test_gateway.py`: `test_silence_checkin_and_signoff_on_relay` |
| Talk for 30 seconds without a pause | Speak continuously for ~30 seconds without long gaps, then pause and give a short cue like “Call me Avery”. | While Twilio reports `clientSpeaking=true`, Levi does not talk over you or fire the 15 s silence check-in. Once you finish, he replies normally. | `tests/test_gateway.py`: `test_long_answer_is_not_treated_as_silence` |
| Press `0` while he is speaking | Trigger a reply and press keypad `0` on the phone while Levi is actively talking (`speaking`). | Current speech stops, Levi speaks the full sign-off once, sends `end`, and hangs up cleanly (`/state` transitions `speaking` → `[listening]` → `thinking` → `sent` → `speaking` → `listening` → `ended` with `reason: signoff`; `interruptible="any"` may emit `listening` before `thinking`). | `tests/test_gateway.py`: `test_keypad_zero_while_speaking_signs_off`, `test_dtmf_and_playback` |
| Cut the server computer's internet for ~5 seconds, then reconnect | Mid-call, disconnect the network on the host running Levi for ~5 seconds (inside the 12 s reconnect window) and restore it on the same public URL. | The call should recover without losing conversation context (and an unanswered turn triggers Levi's recovery line). If the WebSocket drops, expect `disconnected` followed by `resumed` on a successful reconnect; a brief interruption may leave the socket intact. Record a failed recovery and the observed end reason (`expired` or `hangup`) if the call ends. | `tests/test_gateway.py`: `test_reconnect_state_feed_and_recovery`, `test_reconnect_and_barge_in`, `test_idle_resumed_call_moves_on`, `test_signoff_reconnect_state_transition` |
| Hang up in the middle of a reply, then call straight back | Give an unsaved name (“Call me Sam”), trigger a reply, hang up while Levi is speaking or thinking, then immediately dial the number again. | Twilio's `POST /voice/after` frees the slot and emits `ended` (`reason: hangup`) with no late events afterward. The immediate redial connects cleanly with a new anonymous call ID, a fresh greeting, and no leftover audio or unsaved name from the cut call. | `tests/test_gateway.py`: `test_hangup_mid_reply_then_immediate_redial`, `test_hangup_during_a_slow_reply_publishes_nothing_after_ended` |

## 5. Test live phrasing separately

Use synthetic stories only. With approval for model usage and data handling, set `LLM_PROFILE=dev`, `GEMINI_MODEL` and `GEMINI_API_KEY`. Run `uv run python -m levi.preflight --model` for one synthetic Gemini request. This may use provider credit. A blocked response, timeout or scripted fallback fails this check.

Restart the server, repeat `--public`, and call with a detail such as “I keep losing my place when the stage lights come on”. Check the server reports `source=model` on that turn. The whole call can sound functional even with a broken provider because the director has backup lines. Identity, consent and sign-off remain scripted.

## 6. Restore the previous setup

Restore the original number handler, URL and method. Set `KILL_SWITCH=true`, restart the server, confirm `/health` reports `voice_enabled=false`, then stop the tunnel. Record the commit, profile, pass or fail, approximate audible delay and which turn failed. Keep identifiers and personal details out of the report.

## Record the result

Copy this table for each real run. Add the date, short commit ID and profile. Replace each untested cell with pass or fail only after listening. Include approximate audible delay and a short symptom for failures. Keep all identifiers, dialogue and account details private.

| Phone check | Result |
| --- | --- |
| Single greeting | Untested |
| Interruption stops old audio | Untested |
| Permission before save | Untested |
| Same caller redial | Untested |
| Fresh redial after deletion | Untested |
| Keypad 0 and full sign-off | Untested |
| Interrupt in the middle of a long reply | Untested |
| Interrupt twice in a row | Untested |
| Interrupt save question, then say “yes” (nothing saved) | Untested |
| Stay silent (~15 s check-in, ~15 s sign-off) | Untested |
| Talk for 30 s without a pause | Untested |
| Press `0` while speaking | Untested |
| Cut server internet ~5 s, then reconnect | Untested |
| Hang up mid-reply, then call straight back | Untested |

## If a check fails

See [runbook: symptom to fix](../robustness/runbook.md#built-today-symptom-to-fix).
