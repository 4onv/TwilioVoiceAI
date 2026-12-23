# Config & secrets

> **Status: partly built.** `Settings` in `levi/config.py` validates the environment at startup. `PERSONA_ID`, `PERSONA_MODE` and `BUDGET_PROFILE` are not settings yet. See the [configuration reference](../api/config.md).

## 1. Purpose
Loads every setting from environment variables (validated at startup), keeps secrets out of git, and makes each swappable layer (persona, mode, LLM, music, voice) a single setting.

## 2. In plain words
It's the **studio's control panel**. Every knob is in one place and labeled, and the keys to the building are kept in a lockbox, never taped to the door.

## 3. Why it exists
- Invariant 4: layers swap by config, not code ([overview](../architecture/overview.md#invariants)). The fallback concept depends on this.
- **The repo must be public** ([rules](https://twilio.devpost.com/rules)). One committed key means a drained account.

## 4. If it didn't exist
Someone hard-codes the Twilio Auth Token "just for testing" and pushes. The repo goes public on submission day, a scanner finds the token within hours, and the account is used for toll fraud. The judges' calls then fail because Twilio suspended the account.

## 5. When it fails at runtime
| | |
|---|---|
| **Blast radius** | Startup (missing config) or the account (leaked secret). |
| **Detection** | Startup validation fails loudly with the missing variable's name; `gitleaks` pre-commit hook and CI scan; GitHub secret scanning on the public repo. |
| **Recovery** | Leak → **rotate immediately** (Twilio Auth Token / API key, LLM key, ElevenLabs key), purge from git history, and check Twilio usage logs for the exposure window. |
| **TTR target** | Rotation ≤ 15 min from detection. |
| **Owner** | Lane D |

## 6. Interface contract
- `.env.example` documents every variable (committed). `.env` holds the real values (git-ignored).
- `Settings` (pydantic-settings) validates types and enums at boot: `PERSONA_MODE ∈ {default, spoken-word}`, `BUDGET_PROFILE ∈ {free, paid}`, `LLM_PROFILE ∈ {fake, dev, demo}`. With `BUDGET_PROFILE=paid`, `ELEVENLABS_API_KEY` is required.
- Team secrets are shared via a password manager vault, never in chat.

## 7. Owner + definition of done
**Lane D.** Done when: the `gitleaks` pre-commit hook is installed by `make setup`; boot fails clearly on a missing secret; the rotation runbook has been rehearsed once (rotate the dev API key).
