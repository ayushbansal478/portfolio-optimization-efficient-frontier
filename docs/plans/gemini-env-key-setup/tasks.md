# Implementation Plan: Gemini environment-key setup

## Overview

Provision the tracked `.env.example` template and the local, git-ignored `.env` placeholder for the existing Gemini advisory layer, verify loader precedence without code changes, and document the setup step in the README. All financial math and the LLM module boundary remain untouched.

## Tasks

### 1. Environment template and local file

- [x] 1.1 Create tracked `.env.example` at the repo root documenting `GEMINI_API_KEY` and `GEMINI_MODEL` placeholders with short comments and no credential values. _Requirements: 1.1, 2.2_
- [x] 1.2 Create the local, git-ignored `.env` from the template with an empty `GEMINI_API_KEY` and commented `GEMINI_MODEL`. _Requirements: 1.3, 2.3_
- [x] 1.3 Verify `.gitignore` rules exclude `.env`/`.env.*` while `.env.example` remains trackable, by checking `git status --porcelain` and `git check-ignore`. _Requirements: 2.1, 2.2_

### 2. Loader behavior and documentation

- [x] 2.1 Run a throwaway example check (output redirected to a temp file, removed afterwards) proving process-environment precedence over `.env` and that an empty key keeps `is_ai_enabled()` false; make no code changes because the loader already satisfies both. _Requirements: 1.3, 3.1, 3.2_
- [x] 2.2 Update the README AI-layer section with the copy-`.env.example`-to-`.env` step, the `GEMINI_API_KEY` paste, and the optional `GEMINI_MODEL` override. _Requirements: 1.4, 4.1_

### 3. Verification checkpoint

- [x] 3.1 Re-run module compile checks and confirm the working tree contains the intended new files only (no `.env` staged or tracked). _Requirements: 2.1, 2.2, 2.3_

## Notes

- No property-based tests apply; verification is example-based per the design document.
- Temporary check outputs are written to untracked files and deleted after use.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1", "1.2"] },
    { "id": 1, "tasks": ["1.3", "2.2"] },
    { "id": 2, "tasks": ["2.1"] },
    { "id": 3, "tasks": ["3.1"] }
  ]
}
```
