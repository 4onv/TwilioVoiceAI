# Backend developer guide

Start with a caller who wants Levi to ask about tomorrow’s audition. Follow that detail across two calls before changing the code. All commands here run from the repository root.

## Trace a redial

```sh
uv sync --locked
uv run python -m levi.sim --caller rehearsal --db :memory:
```

| Enter, one line at a time | What to look for | Where it happens |
| --- | --- | --- |
| `Call me Avery. My audition is tomorrow.` | Levi asks to save a name and topic. There is no new profile yet. | `Director.on_caller_turn` sets `Session.pending`. |
| `Yes, please.` | Levi promises a follow-up only after the write succeeds. | `Memory.upsert_profile` commits the row. |
| `/call` | The opener asks Avery how the audition went. | `Director.start` reads the profile into a fresh session in `FOLLOW_UP`. |
| `I got the part!` then `/call` | A celebration, then a greeting with the name and no audition question. | The director writes an empty topic and retains the name. |
| `Forget me` then `/call` | A fresh introduction. Finish with `/quit`. | `Memory.forget` deletes the row. The director clears conversation history. |

The simulator keeps this database until you quit. It exercises dialogue without the network, playback events or the gateway’s timing loop. Use [the test guide](testing.md) to cover those separately.

## Choose the right file

| Change | Edit | Constraint |
| --- | --- | --- |
| Opening lines, facts or topics | `personas/levi.yaml` | `load_kit` in `levi/director.py` validates the file on startup. Provide at least two openers and one topic. Restart after edits. |
| Everyday talk and open-ended lines | `personas/levi_general.yaml` | See [how the lookup works](../api/modules.md#character-dialogue). Restart after edits. |
| Intent, consent, timers or sign-off | `levi/director.py` | `Session` belongs to one call. `Director` is shared, including its opener rotation. Keep caller details on the session. |
| Model phrasing | `levi/voice.py` | `phrase` can rewrite a `Reply` only when `improvise=True` and a provider exists. Keep consent, identity and sign-off scripted. |
| Persistence | `levi/memory.py` | Implement `MemoryPort` for a new store. Preserve lookup, replacement and deletion. The director currently handles SQLite exceptions specifically. |
| Admission, playback, reconnect or state | `levi/server.py` | Keep the signed callback and socket in the same process. See the [call lifecycle](../architecture.md) and [wire format](../api/websocket.md). |
| Limits or credentials | `levi/config.py` | Update `.env.example`, validation, [configuration](../api/config.md) and relevant tests together. |

## Add a topic in one small change

For a rehearsal, try a **showcase**. This is an example patch. Add one entry under the existing `topics` mapping in `personas/levi.yaml`.

```yaml
  showcase: "Which part of the showcase are you most excited about?"
```

Use a lowercase, plain word that sounds natural in “How did your ___ go?” The director interpolates keys into a word-boundary regular expression and picks the first matching key in file order. Avoid punctuation with regex meaning and accidental overlaps. Only offer topics suitable for saving.

Add this top-level case to `tests/transcripts.yaml`.

```yaml
showcase:
  - ["Call me Jo. My showcase is tomorrow.", "Can I save"]
  - ["No thanks", "this call"]
  - ["/call", "virtual"]
  - ["Call me Jo. My showcase is tomorrow.", "Can I save"]
  - ["Yes", "next time"]
  - ["/call", "Jo, Levi here. How did your showcase go?"]
  - ["Forget me", "cleared"]
  - ["/call", "virtual"]
```

```sh
uv run pytest -q tests/test_engine.py -k showcase
uv run pytest -q
```

The new case should pass with the kit change. If the first assertion fails, check spelling and indentation before touching the director. A simple topic needs no schema change. Existing profiles store the topic string, so renaming a shipped key also needs a plan for old rows.

## Keep the call consistent

- A final prompt consumes the previous consent opportunity. A different question, interruption or relay error can invalidate it. Never treat an unrelated “yes” as permission. A private number cannot save a profile.
- The gateway keeps up to ten history entries in memory. Only selected turns enter model history. SQLite holds a keyed profile with a name and topic, and a separately approved ending in `shows`. A caller key is pseudonymous. Treat the file as private.
- The gateway cancels the current reply on interruption. Let cancellation propagate through any new model adapter. `phrase` checks the buffered response before sending any words. On timeout or provider failure, the director’s scripted line remains available.
- Before review, run [the regression checks](testing.md). If you change the message sequence, exercise the [dashboard reader](frontend.md) and compare [local timings](performance.md) on the same machine.
