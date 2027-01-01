# Modules & CLI

The backend is one Python package, `levi`.

| Module | What it does | Main names |
|---|---|---|
| `levi/server.py` | HTTP routes, sockets and call limits | `create_app()`, `Call` |
| `levi/director.py` | Decides what happens on each turn | `Director`, `Session`, `Reply`, `Kit`, `load_kit()` |
| `levi/voice.py` | Optional Gemini phrasing and output checks | `phrase()`, `allowed()`, `Gemini`, `Output` |
| `levi/show.py` | Routes choices, undo and story callbacks using the persona file | `Show`, `ShowKit` |
| `levi/lookup.py` | Matches everyday talk to a written reply, even when the wording differs a little | `Lookup.find()` |
| `levi/memory.py` | Saves caller profiles in SQLite | `Memory`, `MemoryPort`, `caller_key()` |
| `levi/config.py` | Loads and checks settings | `Settings` |
| `levi/sim.py` | Text simulator, and the conversation loop it shares with the browser chat | `Chat`, `python -m levi.sim` |
| `levi/notes.py` | Turns `personas/levi.yaml` into short notes for the browser model | `load_character()` |
| `levi/chat.py` | Local service behind the browser chat page. Separate from the phone server. | `create_app()` |
| `levi/preflight.py` | Checks local settings. `--public` exercises a trusted endpoint with a synthetic caller. `--model` makes one Gemini request. | `python -m levi.preflight` |
| `examples/` | A Python `/state` reader and a local relay benchmark | `python -m examples.state_feed`, `python -m examples.benchmark` |
| `frontend/` | The Booth: shared contract (`shared/`), Node server (`server/`) and React UI (`web/`), plus the browser chat page (`web/chat.html`). It is not part of the Python package. | `npm run dev` in `frontend/` |

The server and simulator use the same director, memory and phrasing code.

## Character dialogue

The director reads short spoken replies from `stories` and `people` in `personas/levi.yaml`. The longer biography provides context for optional phrasing. The detailed family notes are writing references. Scripted questions about a character use only the approved spoken lines.

Everyday talk comes from `small_talk` in `personas/levi_general.yaml` and `examples` in `personas/levi.yaml`. To add some, list what a caller might say under `heard` (or `also`) and what Levi answers under `replies` (or `levi`), then restart.

- Close wording also matches: "Your music sounds terible" finds the reply to "Your music sounds terrible."
- "I", "you" and "not" must agree, so "I'm single" is not treated as "Are you single?"
- The lookup runs after the safety, memory, name, event, show and story rules.
- Serious news such as “my mom died” gets a gentle line, even next to good news or an event, unless the whole message matches a written phrase. On a follow-up, “it was awful” still answers the question.
- “Almost”, “I wish”, “maybe” and similar words stop a match, so “I almost passed” isn't celebrated.
- Questions about his music or career get the EP story. Opinions such as “I hate your music” go to the lookup, and a pending follow-up stays open.
- “u”, “ur” and “r u” are read as “you”, “your” and “are you” before any rule runs, including the safety rules.
- Each written reply is said once per call. After that, or when nothing matches, Levi uses a line from `fallbacks`. Heavy news without its own reply gets one from `gentle`.

Try “What are you working on?”, “Yeah!” and “Tell me more.” A bare yes advances a story only after an invitation. A new topic replaces that invitation. Only the separate save question can authorize storage.

## Simulator

Talk to Levi in your terminal, with no phone or account:

```bash
uv run python -m levi.sim --caller sam --db :memory:
```

| Option | Default | Purpose |
|---|---|---|
| `--caller` | `sam` | A made-up caller name. Use the same one to be remembered. |
| `--db` | `simulation.sqlite` | Where profiles are saved. `:memory:` keeps nothing after you quit. |
| `--live` | Off | Sends the conversation to Gemini. Needs `LLM_PROFILE=dev` or `demo` and the Gemini settings. |

Type `/call` to hang up and redial, or `/quit` to exit. Each reply shows the scene and where
the words came from, such as `[HANG / script]`. The simulator has no audio, timers or reconnects.

## Browser chat

`npm run dev:chat` in `frontend/` starts `levi/chat.py` on port 8090 and the page at `http://127.0.0.1:5173/chat.html`. See [Try Levi](../getting-started/try-it.md#chat-in-the-browser).

The page opens one WebSocket per call at `/talk`:

| Step | Message |
|---|---|
| Page starts the call | `{"caller": "<random ID kept in the browser tab>"}` |
| Levi speaks | `{"text": "...", "ended": false, "source": "script"}` |
| Caller types | `{"text": "...", "model": false}` |
| Service asks the page for a draft | `{"ask": {"id": 1, "caller": "...", "said": "...", "before": "...", "detailed": false}}` |
| Page answers | `{"id": 1, "draft": "...", "spare": "..."}` |

When `ended` is `true`, the service closes the socket. A message in any other shape closes it with `1008`. Pages from other addresses are refused with HTTP `403`. Saved notes stay in memory and are gone when the service stops. It never reads `.env` or calls Gemini.

### The browser model

`model` is `true` once the page has loaded its own model. The director still decides every turn. Only turns it marks as open-ended ask for a draft, so crisis, age, identity, memory and goodbye replies always come from the script. `source` is `model` when a draft was used.

A draft is cut to two finished sentences and must pass `allowed()`. If it fails or is empty, Levi says `spare`, the closest line of his own from `personas/levi.yaml`. If that fails too, or the page takes over 30 seconds, he says the scripted line.

`detailed` is `true` when the caller writes 18 words or more, or asks for detail (“describe”, “explain”, “tell me everything”). The limit is then four sentences and 520 characters. Phone calls always keep the two-sentence limit.

In `frontend/web/src/chat/`:

1. `GET /character` returns the character text, the example replies and the notes, all from `personas/levi.yaml`.
2. `brain.worker.ts` loads Qwen3 0.6B and a small embedding model with WebLLM, off the main thread.
3. `download.ts` fetches the model files and counts the bytes for the progress bar. A dropped file is tried again, and finished files are kept.
4. `brain.ts` turns each phrase that describes a note into a vector and keeps them in memory. There are only a few dozen notes, so there is no database. Casual typing (“whats ur fav”) is written out before the lookup.
5. The character and examples are prefilled at load. The chat carries on for up to three turns and then starts again from the character, because a model this small begins to repeat itself. A short follow-up still gets the last exchange.
6. If a question matches a note in Levi's own words and the answer shares nothing with it, or the answer is a flat “No”, he says the note.

`ABOUT` in `levi/notes.py` holds the phrases each note is found by, separated by commas.

## Director

```python
director = Director(memory, load_kit())
reply = director.start(session)
reply = director.on_caller_turn(session, "Call me Sam.")
```

| Method | When it runs | Result |
|---|---|---|
| `start(session)` | The call connects | A greeting. Asks about the saved topic if there is one. |
| `on_caller_turn(session, text)` | The caller finishes speaking | The next reply |
| `on_tick(session, now, soft, hard)` | About once a second | A nudge, wind-down or sign-off, or `None` |
| `finish(session)` | The call should end | The sign-off |

Each returns a `Reply` (`on_tick` may return `None`):

| Field | Meaning |
|---|---|
| `text` | What to say |
| `improvise` | `True` if the model may reword it |
| `end` | `True` if the call ends after this line |

`on_caller_turn` checks these in order, and the first match wins:

1. Self-harm
2. "Forget me". "Don't forget me" keeps the notes.
3. Caller is under 18
4. Goodbye
5. Attempts to change the rules
6. "Are you real?"
7. Saved note controls, a pending save answer or a name lookup
8. [Open mic](../getting-started/try-it.md#play-the-open-mic) and direct questions about Levi
9. Answer to a follow-up
10. Name and topic, including the save question
11. Open conversation

Only steps 9 and 11 can produce a reply the model may reword. The director alone changes the
scene or saves data.

## Caller safety

The line is for adults. The director uses a scripted sign-off for recognized under-18 disclosures. It does not verify ages. A recognized self-harm phrase takes priority over the age check and uses this fixed response from `levi/director.py`.

> I'm glad you told me. If you're in immediate danger, call local emergency services now. Can you reach someone you trust?

The response avoids assuming a caller’s country. The gateway cannot dispatch help or connect a caller to a counselor. It does not end the call solely for this response. The age rule also covers phrases such as “I just turned 15”, “almost 18” and “in eighth grade”. It skips measurements such as “10 years sober” or “5 foot 10”, and an unfamiliar word after the number still counts as an age. The rules match limited English phrases and can miss paraphrases. Review this behavior with the team before opening the line to the public. See [NIMH guidance on finding help](https://www.nimh.nih.gov/health/find-help) and [helping someone connect with support](https://www.nimh.nih.gov/health/publications/5-action-steps-for-helping-someone-in-emotional-pain).

## Memory

```python
class MemoryPort(Protocol):
    def get_profile(self, key: str) -> tuple[str, str] | None: ...  # (name, topic)
    def upsert_profile(self, key: str, name: str, topic: str) -> None: ...
    def get_show(self, key: str) -> str: ...
    def save_show(self, key: str, ending: str) -> None: ...
    def forget_show(self, key: str) -> None: ...
    def forget(self, key: str) -> None: ...
```

The separate `shows` table holds a caller key and one approved ending ID. A show save never writes the caller's name or event. Say “What did you save?” for a list of stored categories, “Forget the show” or “Forget about the show” to drop that ending or “Forget me” to delete both records in one transaction. A new call prioritizes the personal follow-up if both exist. Say “What happened next?” to hear the show news.

A profile holds a first name, if given, and one topic from `personas/levi.yaml`. It is saved
only after the caller says yes. The key is `HMAC-SHA256(MEMORY_SECRET, phone number)`; the
phone number and transcript are never stored.

A database error never ends the call:

| What failed | What happens |
|---|---|
| Loading a profile | Levi treats the caller as new and saves nothing in that call |
| Saving or erasing | Levi says it did not work |
| Clearing an answered topic | Nothing is said, and Levi may ask about it again |

## Phrasing

`phrase()` returns an `Output` with `text`, `first_ms` (time to the model's first words) and
`source`:

| `source` | Meaning |
|---|---|
| `script` | The director's own line. The model was off or not allowed. |
| `model` | Gemini's wording, after passing the checks |
| `guard` | Gemini's wording was rejected, so the director's line was used |
| `fallback` | Gemini failed, stopped before finishing or took over 2.5 seconds, so the director's line was used |

The whole reply is checked before any of it is spoken. `allowed()` rejects text over 260
characters or two sentences, digits, links, markup, flirting, and claims to be human or to
have saved or deleted something. These are simple pattern checks and can miss rephrasings.

## Tests and commands

| Command | What it does |
|---|---|
| `make check` | Linting, formatting and all tests |
| `make sim-suite` | Conversation tests only |
| `make sim CALLER=sam` | Simulator, saving to `simulation.sqlite` |
| `make dev` | Server on port 8080 |
| `make docs` | This site on port 5173 |
