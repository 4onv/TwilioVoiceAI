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

## If a check fails

See [runbook: symptom to fix](../robustness/runbook.md#built-today-symptom-to-fix).
