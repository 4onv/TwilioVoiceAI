# Four lanes

**Why you should care:** four people touching the same files at the same time collide. Four people working to clear **contracts** compound. Each lane owns specific components and talks to the others only through the interfaces in the dossiers, plus the transcript fixtures. So nobody waits on anybody.

| Lane | Name | Owns | Produces for others | Consumes from others |
|---|---|---|---|---|
| **A** | Agent behavior & conversation design | `personas/**` (bible, lore, storyline, lines, bits, genres, modes), variety rules, boundary *policy and lines*, regression transcript *content* | A validated kit; transcripts that define "correct behavior" | Stage-direction format (B); metrics and review findings (C) |
| **B** | Core engine & tools | Gateway, director, character-core compiler, LLM adapter, guard *code*, hook writer, music port | A working `sim` and a live `/ws`; events per the log schema | Kit schema (A); `MemoryPort` (C); webhook + config (D) |
| **C** | Memory & feedback pipeline | Memory store + schema, event log, sim harness and runner, metrics, the weekly review | `MemoryPort` implementation; `make sim-suite`; `make report` | Event emissions (B); transcripts (A) |
| **D** | Platform, voice & judge experience | Twilio account, number, CR voice config, webhook, audio store, cost guard, hosting, browser page, secrets, **demo video and submission** | A reachable dev number; deploys; the budget dashboard; the video | A working call path (B); the persona voice brief (A) |

## How the lanes avoid blocking each other

```mermaid
flowchart LR
  A[Lane A<br/>kit + transcripts] -- kit schema --> B
  A -- transcripts --> C
  B[Lane B<br/>engine] -- events --> C
  C[Lane C<br/>memory + harness] -- MemoryPort + sim-suite --> B
  D[Lane D<br/>platform] -- /voice + TwiML + hosting --> B
  B -- /ws session --> D
  C -- metrics --> A
```

| Dependency | Stub that unblocks it from day 1 |
|---|---|
| B needs memory before C finishes | `InMemoryMemoryPort` (dict-based) behind the same interface (C ships it on day 2) |
| B needs an LLM before keys and spikes are done | `FakeProvider` with scripted replies |
| C's harness needs the director | The harness talks to the `Director` interface; B ships a trivial one-scene director on day 3 |
| A needs to hear lines before the engine is done | `make sim LLM_PROFILE=dev` with only the character core; or paste the stage direction into any chat UI |
| D needs a server for the number | The starter repo's echo server until B's `/ws` lands |

## Definition of done (every lane, every task)

- Code + tests + the dossier updated if the contract changed.
- `make check` green.
- If behavior changed: transcript added or updated, plus metrics before/after in the PR.

## Lane assignment tips

- **Newest teammate → Lane A or C.** Lane A is mostly writing and testing in text, and is high-impact for Track 2. Lane C is well-scoped Python with clear tests.
- **Most backend-experienced → Lane B.**
- **Most comfortable with cloud and video → Lane D.**
