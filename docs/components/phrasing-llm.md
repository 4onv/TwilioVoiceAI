# Phrasing LLM adapter

> **Status: partly built.** `levi/voice.py` supports scripted lines and Gemini only, with an output filter and a fallback to the script. There is no second provider.

## 1. Purpose
Sends a stage direction plus recent history to a language model and streams back Levi's spoken reply (with audio tags) and any proposed tool calls. The provider sits behind one interface.

## 2. In plain words
It's **the actor's mouth**. It gets the card from the script supervisor and says the line in Levi's voice, improvising the exact words. It doesn't decide the plot.

## 3. Why it exists
- **Improvisation** is a named Track 2 quality. Only a language model can riff on *your* words in the moment.
- **The adapter** lets us develop on a free or cheap model and demo on a stronger one ([ADR-003](../adr/003-llm-ladder.md)), and switch providers in one line if one has an outage.

## 4. If it didn't exist
If there were no LLM, Levi would be a phone tree with a nice voice. If there were no *adapter*, the Gemini SDK would be imported in nine files. Then the free tier hits its rate limit during the dogfood call, and switching to a backup model takes an afternoon of refactoring instead of an env var.

## 5. When it fails at runtime
| | |
|---|---|
| **Blast radius** | One turn, or all calls during a provider outage. |
| **Detection** | No first token within 1.5 s; HTTP 429/5xx; empty or invalid output (e.g., markdown, a list, "As an AI"). |
| **Recovery** | 1) At **1.5 s** with no token: say a **bridge line** from `lines/recovery.yaml` (*"[humming] …hold that thought, my brain's buffering"*) while waiting. 2) At **4 s**: cancel and retry once on the **backup model**. 3) Still failing: switch the session to **canned mode** (the variety engine picks pre-written lines per scene), and Levi wraps up kindly. Bad output → the guard post-check rejects it and asks for a regeneration (max 1), else canned line. |
| **TTR target** | Caller hears *something* within 1.5 s, always. |
| **Owner** | Lane B |

## 6. Interface contract
```python
class PhrasingLLM(Protocol):
    async def speak(self, sd: StageDirection, history: list[Turn],
                    tools: list[ToolSpec]) -> AsyncIterator[Token | ToolCall]
    def cancel(self) -> None
# providers: GeminiProvider, AnthropicProvider, FakeProvider (scripted, for tests)
```
- **Emits:** `llm.request{model}`, `llm.first_token_ms`, `llm.tokens_out`, `llm.error{code}`, `llm.fallback{to}`.
- **Output contract:** plain spoken English; ≤ `sd.max_sentences`; audio tags only from `sd.audio_tag_palette`; no markdown.

## 7. Owner + definition of done
**Lane B.** Done when: the fake provider drives the whole sim suite deterministically; the timeout/backup/canned chain is tested with fault injection; p50 first token ≤ 700 ms on the dev model, measured; the provider switch is one env var.
