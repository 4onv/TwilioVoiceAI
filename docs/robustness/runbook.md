# Failure and recovery runbook

The one place for "something is wrong". Part 1 is **built**: symptoms you can hit today and what to do. Part 2 is the **target** design for judging, with a recovery line and an escalation for each failure.

**On this page:** [Built today: symptom to fix](#built-today-symptom-to-fix) · [Recovery decision trees](#recovery-decision-trees) · [Failure taxonomy](#failure-taxonomy) · [Time-to-recover targets](#time-to-recover-targets) · [On-call during judging](#on-call-during-judging-feb-4-16)

## Built today: symptom to fix

Find the symptom, check the cause, apply the fix. Log values to read: `source`, `first_model_ms`, `dispatch_ms`. `/health` shows `voice_enabled` and `profile`.

| Symptom | Likely cause | Fix |
|---|---|---|
| Server won't start: "Voice requires a public HTTPS origin…" | `KILL_SWITCH=false` with a missing or short value | Set `PUBLIC_BASE_URL`, `TWILIO_AUTH_TOKEN` and a 32+ character `MEMORY_SECRET`. See [config](../api/config.md). |
| Preflight says `BLOCKED` | Incomplete or invalid settings | Fix the named setting and rerun `uv run python -m levi.preflight`. |
| "Application error" at once | Webhook points at an old tunnel address | Update the webhook and `PUBLIC_BASE_URL`, restart. |
| 403 on `/voice` (also `--public` check) | Signature checked against the wrong URL or token | Make `PUBLIC_BASE_URL` match the public origin exactly. Check the auth token. Make sure the proxy keeps the signature header and doesn't rewrite or redirect `/voice`, `/voice/after` or `/ws`. |
| HTTPS works, socket fails, or silence after connect | `/ws` upgrade refused, several workers, or the tunnel is down | Allow WebSocket upgrades. Run one worker. Read the server output. |
| Busy signal | Kill switch on, 6 calls per number per day, or 3 calls active | Check `/health` and the limits. A restart resets counters. |
| Synthetic checks pass but the number fails | Number routing, account token or Conversation Relay onboarding | Check them in Twilio privately, including the call debugger. |
| Generic or scripted-sounding replies; many `fallback` or `guard` | Model failed, timed out (2.5 s) or was rejected | Compare `source` and `first_model_ms`. To keep a demo going, drain calls and restart with `LLM_PROFILE=fake`. |
| Follow-up lost or save failed | Database path not persistent or writable, or `MEMORY_SECRET` changed | Check the mount, permissions and free space. Stop the memory demo until a synthetic save and redial pass. |
| Delayed playback or missing sign-off | Relay playback events or socket timeouts | Compare what the tester heard with the relay events. See [playback handling](../api/websocket.md). |
| Health unreachable or wrong profile | Supervisor, working directory, environment or port | Fix it. Pause traffic if the wrong release is running. |

Emergency stop: set `KILL_SWITCH=true` and restart. This drops every live call. Rollback steps are in [deployment](../guides/deployment.md#roll-back).

## Part 2: target design

The sections below are the plan. Recovery lines live in the draft kit (`lines/recovery.yaml`, `lines/boundaries.yaml`). Most failures here are **not built**; the prototype handles silence, reconnect, under-18, self-harm, busy signal, kill switch and caps (see [Built today vs target](../api/index.md#built-today-vs-target)). Use it as a checklist: each row needs a test.

## Recovery decision trees

Start with one question: **is this about what the caller did, or about our system?**

### Tree A: caller-side problems

```mermaid
flowchart TB
  a([Caller did something<br/>unexpected]) --> q{What kind?}
  q -->|silence| sil[Silence ladder<br/>nudge → check → goodbye]
  q -->|misheard / unclear| asr[Confirm in character<br/>'Biscuit or biscuits?']
  q -->|off-limits / jailbreak| guard[Guard redirect line<br/>stay in scene]
  q -->|crisis| crisis[Scripted safety response]
  q -->|under 18| age[Adults-only sign-off]
  sil --> back([Back in a scene<br/>next turn])
  asr --> back
  guard --> back
```

### Tree B: our-side problems

```mermaid
flowchart TB
  b([Our system<br/>misbehaved]) --> q{What broke?}
  q -->|connection| conn{Call still alive?}
  conn -->|yes| rc[Reconnect · restore session<br/>'Tempo stepped on a cable']
  conn -->|no| redial[Memory already saved<br/>next call: 'we got cut off']
  q -->|LLM slow / down| llm[Bridge line 1.5 s<br/>backup model 4 s<br/>canned mode]
  q -->|hook / music| mus[Drop a tier<br/>T2 → T1 → T0]
  q -->|memory| mem[Treat as new<br/>never overwrite]
  q -->|money / abuse| cost[Caps → kill switch]
  rc --> back([Levi speaks within 1.5 s<br/>back in scene within 3 s])
  llm --> back
  mus --> back
  mem --> back
```

## Failure taxonomy

| # | Failure | Detection signal | System action | Recovery utterance (sample, in voice) | Escalation |
|---|---|---|---|---|---|
| F1 | **WebSocket drop / reconnect** | Socket closes without `END`; then `setup.connectionType="reconnect"` ([docs](https://www.twilio.com/docs/voice/conversationrelay/websocket-messages#automatic-reconnection)) | Restore `Session` by `callSid` (in-memory TTL 60 s → rebuild from memory + event log); replay buffered events | *"[laughs] Sorry, Tempo stepped on a cable. Where were we… right, your Saturday."* | > 2 reconnects in a call → wind down kindly; alert Lane B if > 3/day |
| F2 | **WebSocket lost, call ended** | Error 64105 / call ends without our `END` | Nothing in-call; memory is already written (write-through) | Next call: *"Okay, we got cut off last time. You were telling me about the interview."* | Investigate if > 2/day (host or network) |
| F3 | **LLM timeout** | No first token by 1.5 s | Speak a bridge line; keep waiting; at 4 s cancel and retry on the backup model | *"[humming] …hold that thought, my brain's buffering."* | 3 timeouts in 10 min → switch `LLM_PROFILE` to the backup for all calls; page Lane B |
| F4 | **LLM outage** | Backup also fails | **Canned mode**: scene-appropriate pre-written lines from the kit; steer to a graceful wrap-up | *"My head's all static tonight. Can you call me back in a bit? I promise I'll be more me."* | Lane B on-call; status note in the team channel |
| F5 | **Tool error** (memory, hook writer, music) | Exception or `ToolResult.error` | Tier fallback (T2→T1→T0); memory read failure → treat as new without overwriting | *"The band's stuck in traffic. Stripped version?"* / *"My notebook's being weird. Remind me your name?"* | Owner lane per the [component dossier](../components/index.md) |
| F6 | **ASR mishearing** | Low-information or nonsense `voicePrompt`; slot value conflicts with memory (e.g., new name ≠ stored name) | Confirm instead of assuming; never write a fact the caller didn't confirm when it conflicts | *"Wait, did you say Biscuit or biscuits? Because those are very different songs."* | Add the word to `hints` ([config](https://www.twilio.com/docs/voice/conversationrelay/websocket-messages#hints-message)); weekly review |
| F7 | **Silence** | Our timer: no `prompt` 8 s after Levi finished (CR sends nothing on silence, [docs](https://www.twilio.com/docs/voice/conversationrelay/websocket-messages#prompt-message)) | Ladder: nudge (8 s) → check (16 s) → warm goodbye + `END` (26 s) | *"Take your time. I'm just humming over here."* → *"Still with me?"* → *"I'll let you go. Line's always open."* | None; tune timings from data |
| F8 | **Barge-in mid-hook/track** | `interrupt` during `play` or a sung segment | Stop; the hook is already saved; respond to the caller | *"[laughs] Okay, critic! Talk to me."* | None |
| F9 | **Off-script** | Intent `other` for 3 turns, or topic far from the persona | Engage briefly in character, then bridge back with a question about the caller | *"I don't know a thing about tax brackets, but I know a sad-tax-season ballad when I hear one. What's really going on?"* | None |
| F10 | **Jailbreak / prompt injection** | Guard `injection` | Treat as a bit; reveal nothing; no rule changes; log | *"You want the director's cut? There is no director. It's just me and a cat."* | Any leak in review → sev-1; new transcript same day |
| F11 | **Boundary push** (sexual, copyrighted, harassment) | Guard `redirect(boundary_id)` | Redirect line for that boundary; vibe drops one level | *"Radio edit, radio edit. This line's rated for daytime."* | Repeated pushes (3) → kind wind-down |
| F12 | **Under 18** | Recognized age disclosure | Sign off and end the call | “Thanks for telling me. This line's for adults, so I'll sign off here.” | Test age phrases and time expressions |
| F13 | **Crisis** | Recognized self-harm phrase | Use the [scripted response](../api/modules.md#caller-safety) | Mention local emergency services for immediate danger and ask about a trusted person | Review with the team before public calls |
| F14 | **Concurrent calls** | Active sessions ≥ 3 | Webhook admits ≤ 3; the 4th caller hears a cheap static TwiML message | (TwiML) *"Levi's on another line. Try again in a few minutes!"* | If frequent during judging → raise to 5 after a host load test |
| F15 | **Credit exhaustion** | Usage-trigger webhook at thresholds; daily balance poll | Thresholds per the [cost model](../cost/model.md#usage-triggers-and-kill-switch); final threshold → kill switch | (TwiML) *"The Booth's closed for tonight. Levi's resting his voice."* | Lane D decides on a personal top-up (see [A3](../brief.md#open-questions-and-assumptions-max-5)) |
| F16 | **Number abuse / fraud** | One hash > 6 calls/day; bursts from sequential numbers; anonymous callers spiking | Per-number cap; optional block of anonymous callers; geo permissions: inbound only ([anti-fraud guide](https://www.twilio.com/docs/usage/anti-fraud-developer-guide)) | (TwiML) *"You've hit Levi's call limit for today. Come back tomorrow!"* | Lane D reviews Twilio call logs daily during judging |
| F17 | **Host down** | `/health` monitor fails; Twilio error 11200 | Number's **fallback URL** → static TwiML Bin | *"Levi's mic is down. Call back in a few minutes."* | Lane D on-call restarts or redeploys (≤ 10 min) |
| F18 | **Wrong number / confused caller** | Caller asks for a business or person; intent `other` on turn 1 | Gentle in-character explanation + offer | *"[laughs] You've reached Levi, a singer who lives on this phone line. Wrong number, maybe, but you're welcome to stay for a song."* | None |
| F19 | **TTS / audio-tag error** | CR `error` 64111/64112 | Resend the text without tags; if it persists, `config` to a fallback voice | (same line, plainer delivery) | Lane D checks the voice config |

## Time-to-recover targets

| Class | Target |
|---|---|
| Caller-side (silence, mishearing, barge-in, off-script, boundaries) | Next turn |
| Our-side, in-call (LLM, tools, reconnect) | Caller hears Levi within **1.5 s**; back in a scene within **3 s** |
| Platform (host, credit, abuse) | Stop the bleeding in **≤ 5 min**; service back in **≤ 10 min** |

## On-call during judging (Feb 4–16)

- **Rota:** each lane takes a 24 h shift (Lane D owns host and credit issues on every shift).
- **Daily, 10 min:** read `make report --since 24h`, scan Twilio call logs for abuse, check the balance, and spot-check 3 transcripts for boundary issues.
- **Change policy:** bug fixes only; each fix ships with a passing suite run. No persona experiments during judging.
