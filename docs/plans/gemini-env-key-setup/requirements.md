# Requirements Document

## Introduction

The portfolio advisor recently gained an optional Gemini advisory layer in `backend/llm_advisor.py`. The module already supports `python-dotenv` and reads `GEMINI_API_KEY` from the environment or Streamlit secrets, but the repository ships no `.env` file and no tracked template, so a contributor cannot discover where the key belongs or enable the AI layer without reading source code. This feature provisions the local environment file and a tracked template, and documents their use, without changing any deterministic financial math or the LLM boundary.

## Glossary

- **App**: the Streamlit portfolio advisor comprising the `backend/` and `frontend/` packages.
- **AI layer**: `backend/llm_advisor.py`, the only module that contacts the Gemini API.
- **API key**: the Gemini credential supplied through the `GEMINI_API_KEY` variable.
- **Local environment file**: a repo-root `.env` loaded at import time of the AI layer via `python-dotenv`; it is excluded from version control.
- **Environment template**: the tracked `.env.example` file that documents supported variable names and placeholder values.
- **Fallback notice**: the human-readable message the AI layer returns when it cannot run because no usable key is configured.

## Requirements

### Requirement 1: Tracked environment template and copy flow

**User Story:** As a developer cloning the repository, I want a tracked template plus a ready local file, so that I can enable the AI layer by pasting my API key into `.env` without inspecting source code.

#### Acceptance Criteria

- 1.1 THE repository SHALL track a root-level `.env.example` documenting `GEMINI_API_KEY` and `GEMINI_MODEL` placeholders.
- 1.2 WHEN a contributor copies `.env.example` to `.env` and pastes a valid Gemini key, THE App SHALL resolve `GEMINI_API_KEY` as available to the AI layer.
- 1.3 IF `.env` contains an empty `GEMINI_API_KEY` value, THEN THE AI layer SHALL treat the key as absent and return fallback notices.
- 1.4 WHERE `GEMINI_MODEL` is set to a non-empty value in `.env`, THE AI layer SHALL use that model in place of its built-in default.

### Requirement 2: Secrets stay out of version control

**User Story:** As a security-conscious maintainer, I want real secrets kept out of version control while the placeholder template stays tracked, so that no credential can leak through a commit.

#### Acceptance Criteria

- 2.1 WHILE the repository's ignore rules remain in force, THE repository SHALL exclude `.env` and `.env.*` files from version control.
- 2.2 THE repository SHALL track `.env.example` as a placeholder-only file containing no credential values.
- 2.3 IF `.env` is absent, THEN THE App SHALL start and every deterministic feature SHALL behave unchanged.

### Requirement 3: Process-environment precedence

**User Story:** As a developer or CI pipeline that sets machine-level variables, I want process-environment values to win over file values, so that shell-injected configuration behaves predictably.

#### Acceptance Criteria

- 3.1 WHEN `GEMINI_API_KEY` is set in the process environment and, with a different value, also in `.env`, THE App SHALL resolve the process-environment value.
- 3.2 WHEN the AI layer module is imported, THE App SHALL load variables from a present `.env` without overriding pre-existing process-environment variables.

### Requirement 4: Documented setup step

**User Story:** As a new contributor, I want the README to explain the copy-and-paste flow, so that enabling the AI layer takes one documented step.

#### Acceptance Criteria

- 4.1 THE README SHALL document copying `.env.example` to `.env` and setting `GEMINI_API_KEY`, including the optional `GEMINI_MODEL` override.
