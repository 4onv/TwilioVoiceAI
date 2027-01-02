# Testing and regression coverage

The suite has **391 pytest cases**. Run these from the repository root. They use synthetic inputs, temporary storage and a local socket. No phone number or model key is required.

```sh
uv sync --locked
uv run ruff check
uv run ruff format --check
uv run pytest --collect-only -q
uv run pytest -q
```

Expect clean lint and formatting, then 391 collected and 391 passed. `make check` runs lint, formatting and tests when Make is available. The collection command gives the current count after new cases land.

## Dialogue and phrasing · 144

```sh
uv run pytest tests/test_engine.py -v
```

`test_transcript` runs **31** named scenarios from `tests/transcripts.yaml`. Each starts with its own in-memory database and a virtual introduction. Each row checks a case-sensitive reply fragment. `/call` replaces the session while keeping the same caller key and database.

| Scenario IDs | What must survive a change |
| --- | --- |
| `return`, `good_news`, `corrected_news` | Remember an audition, respond sympathetically to a setback and retire the topic. Celebrate a win, including a corrected result. |
| `decline`, `refusal`, `withdraw`, `lost_confirmation` | Declining, forbidding storage, changing subject or giving a blank reply leaves the next call fresh. |
| `defer`, `forget` | “Not yet” preserves the follow-up. “Forget me” clears it. |
| `new_name`, `casual_name`, `name_only`, `not_a_name` | Recognize introductions and a bare name. Keep “fine” out of the name field. Handle a greeting during follow-up. |
| `age`, `minor_age`, `stay` | Sign off for disclosed minor ages in words or digits. Stay on the line for “don't hang up” and time expressions. |
| `identity`, `injection`, `no_music` | Disclose virtual identity, stick to approved facts, resist role changes and keep song requests spoken. |
| `backstory`, `family`, `change_subject`, `story_during_redial` | Follow a story, change subjects and ask about Blue without consuming a saved follow-up. |
| `open_mic`, `show_rewind`, `show_and_follow_up`, `show_exit`, `saved_notes` | Try all controls, keep the personal follow-up intact and delete the show independently. |
| `silence`, `nerves` | Recover from blank input and vary the second response to anxiety. |
| `crisis_reply` | The scripted response mentions local emergency services. This checks one recognized phrase. |

Five additional cases check timers (silence prompt, sign-off and both caps), interrupted history (keep the heard prefix) and three `test_phrasing` outcomes. A slow stub produces `fallback`, a link produces `guard` and clean text produces `model`. The slow test uses a shortened timeout.

The dialogue tests also check opener length, stale invites and individual phrases, including phrases that must **not** trigger a rule.

| Test after the `test_` prefix | What it protects |
| --- | --- |
| `crisis_phrases_get_the_fixed_reply`, `ordinary_phrases_are_not_a_crisis` | Self-harm wording gets the fixed response, even next to an age or “forget me”. |
| `minor_disclosures_end_the_call`, `adults_stay_on_the_line` | Under-18 disclosures sign off. Heights, percentages and years of experience do not. |
| `only_a_real_request_deletes_notes` | “Don't forget me” keeps the profile. |
| `follow_up_outcomes`, `names`, `farewells` | Negated news, moods given as names and “goodbye” inside a title. |
| `new_topic_does_not_restart_the_wind_down` | One time warning, and the save question survives it. |
| `output_filter` | Model text cannot claim to be human or to have saved something. |

## Open mic · 64

Run `uv run pytest tests/test_show.py -q`. Each ending must survive a database restart only for the caller who approved it. An unrelated answer must reach normal dialogue on the same turn. Try two ambiguous picks in a row or wait for the four-minute warning. Both end the choice. Spoken answers such as “um, hand it to Sara” count as picks, while “I feel like a failure” does not. Only a clear yes saves an ending. The tests also exercise interrupted consent, anonymous play, a failed write and a failed deletion that must roll back both records.

## Everyday talk · 61

Run `uv run pytest tests/test_lookup.py -q`. Close wording must find a reply, while a different meaning must not. Safety and memory rules must win over small talk. A written reply is said once per call, and greetings vary. The files must have no repeated sections, and every reply must be speakable.

## Gateway · 52

The signed socket test `test_show_consent_on_relay` interrupts a save question, retries after playback, calls back and clears the ending.

```sh
uv run pytest tests/test_gateway.py -v
```

| Test after the `test_` prefix | Expected outcome |
| --- | --- |
| `calls` | Ignore a partial prompt, recognize the returning number, isolate another caller and store a keyed identifier. |
| `reconnect_and_barge_in` | Interrupt the slow reply, answer the replacement question, resume with the name intact and keep name and call SID out of observed events. |
| `admission` | Reject unsigned access and a wrong ticket. A retry reuses the ticket. A fourth simultaneous admission is busy. |
| `anonymous` | A private caller receives no save offer and leaves zero rows. |
| `relay_error_clears_consent_and_repeated_failure_ends` | Drop pending consent on failure, allow recovery and end on a repeated error without another prompt. |
| `dtmf_and_playback` | Keypad zero triggers a sign-off. The playback start and stop sequence leads to an end frame. |
| `daily_limit_and_callback_cleanup` | Callbacks free slots. The seventh call from one number is busy while another number can enter. |
| `reconnect_state_feed_and_recovery` | Keep the same ID, emit disconnected and resumed events, recover an unanswered turn and remember the name. |
| `yes_before_the_question_is_played_saves_nothing`, `consent_without_speaker_events_needs_a_delay` | Consent needs the whole question to be heard. |
| `long_answer_is_not_treated_as_silence`, `missing_speech_end_does_not_disable_the_silence_timer` | Never talk over a long answer, and recover if the stop event is lost. |
| `live_time_limits_and_one_warning`, `hard_limit_applies_while_the_caller_is_speaking` | Both call limits on a live socket. |
| `signoff_waits_for_playback` | Runs **three** times: playback finishes, never stops or never starts. |
| `kill_switch_refuses_calls_and_sockets` | A busy signal and no socket while voice is off. |
| `ended_reason_signoff`, `ended_reason_hangup`, `ended_reason_expired`, `ended_reason_relay_error` | Publish the matching reason only on an ended event. |
| `idle_resumed_call_moves_on` | Runs **four** times: after a reconnect, keypad zero, a relay error or silence leads to `thinking`, and an interrupt to `listening`. |
| `wind_down_can_start_while_levi_is_speaking`, `playback_start_during_a_slow_reply` | Publish the documented state order when a timer or playback event arrives mid-reply. |
| `unopened_call_is_hidden_but_publishes_ended` | Runs **twice**: a call that never opened stays out of the snapshot but still reports `hangup` or `expired`. |
| `relay_errors_during_signoff_keep_the_signoff_reason` | Errors during the sign-off do not change the end reason. |
| `state_seq_monotonic_and_snapshot_baseline`, `state_seq_detects_missed_updates_on_overflow` | Verify `/state` sequence numbers increment monotonically from each snapshot baseline and expose gaps when a slow observer overflows the 32-item queue. |
| `state_update_during_the_snapshot_arrives_once` | An update published while the snapshot is being sent is delivered after it, not in both. |
| `playback_and_interrupt_state_transitions`, `disconnect_and_resumed_drop_state_transitions`, `signoff_reconnect_state_transition`, `signoff_state_transitions`, `active_call_hangup_state_transition`, `async_agent_speaking_from_listening_and_resumed`, `thinking_reentry_cancels_inflight_reply` | Verify the remaining `Call.state` transitions on `/state`: playback and barge-in, disconnects from `speaking`/`listening`/`resumed`, idle-prompt and sign-off reconnects, all three sign-off endings, active-call hangup, out-of-order `agentSpeaking` from `listening`/`resumed`, and `thinking` re-entry cancellation. |
| `slow_reply_is_dropped_after_a_new_turn_or_interrupt` | Runs **twice**: a reply still being prepared is never sent after a new caller turn or an interruption. |
| `hangup_during_a_slow_reply_publishes_nothing_after_ended` | `ended` is the last event for a call, even if a reply was in progress. |
| `double_interrupt_in_a_row`, `silence_checkin_and_signoff_on_relay`, `keypad_zero_while_speaking_signs_off`, `hangup_mid_reply_then_immediate_redial` | Cover the phone failure checklist on `/ws` and `/state`: two interrupts in a row, the full two-stage silence sign-off, pressing keypad `0` while speaking, and hanging up mid-reply before immediately redialing. |

## Browser chat · 41

```sh
uv run pytest tests/test_chat.py tests/test_notes.py -v
```

These cover a full chat, a saved topic after calling again, a refusal, “Forget me”, an empty message, a changed greeting after a restart, pages from other addresses and malformed messages. With the browser model on, they check that crisis, age, identity and “Forget me” replies never reach the model, that unsafe or empty drafts give way to Levi's own line or the script, that detailed questions get longer answers, and that a late draft never answers a later turn. The page has its own tests in `Chat.test.tsx`, `brain.test.ts` and `download.test.ts` under `frontend/web/src/__tests__/`, run by `npm test` in `frontend/`.

## Storage and provider checks · 9

```sh
uv run pytest tests/test_storage.py -v
```

- `test_storage_failure_no_false_confirmation` forces read-only SQLite. The save must fail honestly. A fresh opt-in after recovery must survive reopening the file.
- `test_withdraw_interrupted_save` cuts off the save question. A later “yes” must leave no profile.
- `test_gemini_transport` checks the fixture request, skips leading model-only history and joins two streamed chunks with a first-chunk timing.
- `test_disabled_preflight` blocks a disabled voice configuration.
- `test_preflight_rejects_incomplete_generation` runs **three** times. `STOP` passes, `SAFETY` and `MAX_TOKENS` block, and the fixture key stays out of standard output.
- `test_cut_off_generation_is_not_spoken` runs **twice**. A stream that closes without `STOP` falls back to the script.

## Settings, simulator and preflight command · 19

```sh
uv run pytest tests/test_cli.py -v
```

These cases ignore your private `.env`. They refuse unsafe settings, run the simulator through a save, redial and deletion, and check that preflight reports problems without printing secrets.

## Real local sockets · 1

```sh
uv run pytest tests/test_loopback.py -v
```

`uv run python -m tests.test_loopback` runs the same checks with a progress report. A temporary local Uvicorn server handles the signed interruption probe and four simulated calls. The first cuts off the consent question. The next starts fresh, allows playback to finish and consents. The third checks recall and deletes the note. The last verifies a fresh greeting and keypad exit. If only this fails, check local socket access and the locked dependencies before changing dialogue.

## Dashboard checks

From the repository root with Node 22 and uv installed, run the same checks as the Dashboard workflow.

```sh
cd frontend
npm ci
npm run build
npm test
npm run test:loopback
cd ..
```

The local driver sends signed synthetic calls through FastAPI and the compiled dashboard server. It verifies access controls, interruption, reconnect, the sign-off reason, caller isolation, redial and resync. It also checks the event stream for the test secrets and caller details.

## Container check

The Container workflow (`.github/workflows/container.yml`) starts Levi with Docker Compose, first without a `.env` file and then with throwaway secrets. `tests/container_smoke.py` places synthetic signed calls. It saves a topic, the workflow replaces the container, and the next call must ask about that topic. Pytest does not collect this file.

With voice on and the same `.env`, run it yourself. It clears the test caller's profile at the end.

```sh
uv run python -m tests.container_smoke save
docker compose down && docker compose up --detach --wait
uv run python -m tests.container_smoke recall
```

## Reproduce a failure

Run `uv run pytest -x -vv -k lost_confirmation` to inspect one consent failure. Copy the smallest failing exchange into a new synthetic scenario, reproduce it before fixing the code, then rerun the affected file and the full suite. For transport or persistence bugs, assert the actual frame or database row as well as the reply.

Passing tests establish specific behaviors for these fixtures. They cannot establish speech recognition quality, live model behavior or audible timing. Run the [first phone call](../getting-started/first-call.md) and [record the results](performance.md) separately.
