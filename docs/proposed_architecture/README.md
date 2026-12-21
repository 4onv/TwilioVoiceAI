# Draft persona kit and regression fixtures

**Status: target design. The engine does not load anything in this folder.** The running prototype reads one file, `personas/levi.yaml` at the repository root. The handbook that used to be built from this folder with MkDocs now lives in the repository's `docs/` folder (VitePress), and this folder is excluded from that site.

## What is here

| Path | What |
|---|---|
| `personas/levi/` | The character as data: persona spine, lore, dated storyline, line banks, bits, genre packs, fallback mode |
| `personas/_schema/` | JSON Schemas that each kit file must pass |
| `tests/transcripts/` | 29 draft adversarial transcripts (see its `README.md` for the format). The runnable suite today is `tests/transcripts.yaml` at the repository root, with 22 scenarios. |
| `scripts/` | `kit_check.py` validates the kit against the schemas. `transcripts_check.py` validates the draft transcripts. |
| `mkdocs.yml`, `requirements-docs.txt` | Left over from the old MkDocs site. Not used by the current handbook. |

## Check the drafts

From this folder:

```sh
uv run --no-project --with pyyaml --with jsonschema python scripts/kit_check.py
uv run --no-project --with pyyaml python scripts/transcripts_check.py
```

## Where this is going

Moving the kit into `personas/` and teaching `levi/director.py` to load it is tracked in the persona-kit work. Until that lands, treat this folder as the plan. See [Persona Kit](../concept/persona-kit.md) and [Built today vs target](../api/index.md#built-today-vs-target) in the handbook.

## Rules we never break

- Secrets only in `.env` (git-ignored). Rotate any key that leaks.
- No real song lyrics anywhere in this repo, tests included.
- Persona, mode, LLM, music and voice are swapped by config, not code.
