# Performance and call results

**Live phone timing is still unverified.** The figures below measure the Python gateway and a simulated relay on one computer. They exclude speech recognition, the telephone network, Gemini, voice synthesis and audio playback.

## Reproduce the local run

```sh
uv sync --locked
uv run python -m examples.benchmark
```

Baseline measured December 19, 2026 (Central time) on Windows with CPython 3.12.9, backend `63d8533` and the locked dependencies. One Uvicorn worker served one synthetic call over loopback. After five warm-up cycles, the script measured 100 cycles using `perf_counter_ns`. Each column is sorted independently. The 50th and 95th observations give the nearest-rank percentiles.

| Interval | p50 | p95 |
| --- | ---: | ---: |
| Replacement prompt to first reply frame | 3.360 ms | 5.323 ms |
| Interrupt to cancellation inside the provider stub | 1.312 ms | 2.099 ms |
| Interrupt to first replacement reply frame | 4.823 ms | 7.281 ms |

### What the script measures

1. A signed synthetic webhook admits an anonymous caller. The script opens the relay socket and verifies the [state reader](frontend.md). Connection setup and the introduction are outside the timed samples.
2. “I'm anxious” starts a stub that would answer after one second. Once the stub starts, the client times sending an interrupt until the stub catches cancellation. This deliberately tests a reply **still being generated**.
3. Once cancellation is observed, the client immediately sends “Are you human?” and times receipt of the first scripted text frame. The longer interval starts just before the interrupt and includes the replacement prompt. The script checks the completed answer for virtual identity and fails on a stale answer.

Repeat on the same machine and revision before comparing changes. This single-call exercise provides no load or capacity estimate. A [Twilio interruption](https://www.twilio.com/docs/voice/conversationrelay/websocket-messages) during actual playback needs a separate listening test.

## Read the server logs

- `first_model_ms` measures time until the first model chunk inside `phrase`. Scripted replies have no model chunk. The guard checks the buffered response before dispatch.
- `dispatch_ms` runs from the start of `speak` through the outgoing text frames. It excludes earlier recognition and later playback. A provider timeout at 2.5 seconds can trigger a scripted fallback.
- Group by `source` (`script`, `model`, `guard` or `fallback`). A fast fallback cannot demonstrate model speed. An observer’s `sent` event cannot demonstrate audible speech.

## First live measurement sheet

Use the [first-call checklist](../getting-started/first-call.md). Record the date, backend revision, host region, profile, model if enabled, voice setting and timing method. Keep scripted and model attempts separate. Use one timing source for both ends of an interval. If only a listener is available, report qualitative observations and leave milliseconds pending.

| Check | Start and stop, or expected outcome | Verified samples | Result |
| --- | --- | ---: | --- |
| Response to an identity question | End of caller speech to first audible answer | 0 | Pending |
| Response to “I'm anxious” with live phrasing | Same interval, verify `source=model` | 0 | Pending |
| Interrupt a spoken greeting | Start of caller speech to old audio stopping. Check for stale words after the next answer. | 0 | Pending |
| Consent and return | Save with permission, redial and hear the right follow-up. Forget, then verify a fresh greeting. | 0 | Pending |
| Sign-off | Hear the entire sign-off once, then confirm the line closes. | 0 | Pending |

Report failed attempts alongside successes, including clipped greetings, silence and late audio. For a small sample, list each interval and the range. Only publish aggregate measurements or brief outcomes. Keep phone numbers, real names, call IDs, transcripts, recordings and credentials out of the handbook.
