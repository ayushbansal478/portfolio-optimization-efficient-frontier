# Design Document

## Overview

Provision the environment-key surface for the existing Gemini advisory layer: a tracked `.env.example` template, a local git-ignored `.env` with an empty placeholder, and README instructions. No behavior of `backend/llm_advisor.py` needs code changes; its import-time `load_dotenv()` call already satisfies the precedence rules below.

## Key Decisions

1. **Template tracked, secret file local.** `.env` is ignored by `.gitignore` (`.env`, `.env.*`), so the durable artifact is `.env.example`, which contributors copy. The local `.env` is created now with an empty `GEMINI_API_KEY` so the file exists for immediate pasting.
2. **No loader changes.** `python-dotenv`'s default `load_dotenv()` does not override existing process-environment variables, which is exactly the precedence the requirements demand (env var wins over file). The module already runs this at import time.
3. **Empty value equals absent key.** `_load_api_key()` strips and truth-tests each candidate, so an empty placeholder keeps `is_ai_enabled()` false and both AI buttons show fallback notices — the app stays fully deterministic until a real key is pasted.
4. **Document the model override.** `GEMINI_MODEL` is included in the template because the advisor honors it when choosing the Gemini model; documenting it prevents ad-hoc edits inside the module.

## Architecture

```mermaid
flowchart LR
    subgraph Repo root
        E1[".env.example<br/>(tracked template)"]
        E2[".env<br/>(local, git-ignored)"]
    end
    E1 -- "copy + paste key" --> E2
    E2 -- "read at import time" --> L["backend/llm_advisor.py<br/>load_dotenv()"]
    L -- "1. process environment" --> K{"key present?"}
    L -- "2. Streamlit secrets" --> K
    K -- "yes" --> AI["AI auto-fill + narrative enabled"]
    K -- "no" --> FB["fallback notices / rules-based summary"]
```

## Components and Interfaces

| Component | Change | Interface impact |
| --- | --- | --- |
| `.env.example` (new) | Documents `GEMINI_API_KEY=` and `GEMINI_MODEL=` with comments | None; consumed by humans |
| `.env` (new, local only) | Same variables with empty values | Read by existing `_load_api_key()` / model selection |
| `.gitignore` | Already contains `.env` and `.env.*`; verified, not changed | None |
| `backend/llm_advisor.py` | None | Public API unchanged |
| `frontend/app.py` | None | None |
| `README.md` | Adds the copy-template step | None |

## Data Models

Environment variables consumed by the AI layer:

| Variable | Consumed by | Empty-value behavior |
| --- | --- | --- |
| `GEMINI_API_KEY` | `_load_api_key()` | Treated as absent; fallback notices shown |
| `GOOGLE_API_KEY` | `_load_api_key()` (secondary) | Same |
| `GEMINI_MODEL` | module default-model selection | Empty value falls back to the built-in default model |

## Error Handling

- Missing or empty key: unchanged existing behavior — both public advisor functions return structured fallbacks with notices; no exception reaches the UI.
- Malformed `.env` lines: `load_dotenv()` tolerates them; the surrounding `try/except` in the module keeps import safe even if dotenv is absent.

## Testing Strategy

Property-based testing does not fit a configuration-file feature; example-based verification is used instead:

1. File-presence checks: `.env.example` exists, contains both variable names, and holds no non-placeholder credential text; `.env` exists locally with an empty key.
2. Precedence example: in a subprocess with `GEMINI_API_KEY` exported to a sentinel value and a different value written in `.env`, importing the advisor and calling `_load_api_key()` returns the sentinel.
3. Empty-key example: with the environment variable unset and an empty key in `.env`, `is_ai_enabled()` returns false.
4. Ignore-rule example: `git status --porcelain` shows `.env.example` (untracked-to-be-added) and never `.env`.

## Correctness Properties

This feature intentionally omits property-based testing. The behavior under change is file presence, ignore-rule membership, and environment-variable precedence — configuration and lookup concerns with no generated-input domain. Example-based verification (the subprocess precedence check and the empty-key check listed above) is the suitable strategy, matching the guidance to skip property tests for configuration-only work.

## Requirement Coverage

- Requirement 1 (template + copy flow): design decisions 1, 3, 4 and the `.env.example` component row.
- Requirement 2 (no secrets in VCS): ignore-rule verification and the tracked/local split.
- Requirement 3 (env-var precedence): decision 2 plus precedence example tests 2 and 3.
- Requirement 4 (documentation): README component row.
