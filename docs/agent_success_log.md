# Agent Success Log — How AI Calls Are Recorded

This document describes the audit trail for the optional Gemini advisory layer. The
agent code lives entirely in `backend/llm_advisor.py`; every call it makes to the LLM
is recorded so the agent's success rate can be measured after the fact instead of
being lost in one-time UI notices.

## Where the logs are stored

- **File:** `data/ai_call_log.jsonl` (at the repository root's `data/` folder)
- **Format:** JSON Lines (JSONL) — one self-contained JSON object per line, in chronological order.
- **Creation:** the `data/` folder is created automatically on the first write. Before any AI
  call happens the file simply does not exist, and the app reports "no calls logged yet".
- **Path resolution:** `backend/ai_call_log.py` derives the path from its own file location
  (`repo_root/data/ai_call_log.jsonl`), not from the current working directory. The log always
  lands in the same place regardless of where Streamlit is launched from.
- **Git:** the file is listed in `.gitignore` (`data/ai_call_log.jsonl`), so usage history is
  never committed.

## Write behavior: append-only, never overwritten

Each AI call appends one new line; existing lines are never modified or deleted. The file
keeps the complete history until you intervene. There is no automatic rotation or size cap.
To reset the metrics, delete the file. To keep only the newest 100 entries:

```powershell
Get-Content data\ai_call_log.jsonl -Tail 100 | Set-Content data\ai_call_log.jsonl
```

## What is recorded (and deliberately not recorded)

Recorded per call:

| Field | Present for | Meaning |
|---|---|---|
| `ts` | all | Local timestamp, `YYYY-MM-DDTHH:MM:SS` |
| `operation` | all | `parse` (auto-fill extraction) or `narrative` (advisory explanation) |
| `status` | all | Outcome, see status table below |
| `latency_ms` | all | Wall-clock duration of the whole call path in milliseconds |
| `ai_enabled` | all | Whether a Gemini API key was resolvable at call time |
| `input_chars` | parse | Length of the user's description (text itself is not stored) |
| `response_chars` | parse | Length of the model's raw JSON response |
| `model_used` | attempted calls | Candidate model that produced the answer |
| `attempts` | attempted calls | Per-model try list with `ok` flag and error strings |
| `error` | failures | Exception summary, truncated to 300 characters |
| `risk_profile` | parse success, narrative | Profile detected or in use |
| `holdings_detected` / `goals_detected` | parse success | Usable rows delivered to the editors |
| `holdings_dropped` | parse success | Holdings skipped because their category could not be mapped to a modeled asset class |
| `raw_holdings` / `raw_goals` | parse success | Rows the model returned before normalization |
| `output_chars` | narrative success | Length of the generated explanation |
| `goals_count` | narrative | Number of goals in the explanation request |

Deliberately **not** recorded: the prompt, the model's raw response text, and the user's
portfolio description. These can contain private financial data, so only character counts
are kept. All string values in an entry are truncated to 300 characters so a single
pathological error message cannot bloat the file.

## Status values

| Status | Operation | Meaning | Counts toward success rate? |
|---|---|---|---|
| `success` | both | Gemini answered and the result was used | yes (success) |
| `error` | parse | LLM/network/JSON failure; friendly notice shown | yes (failure) |
| `fallback_error` | narrative | Gemini failed; deterministic fallback narrative returned | yes (failure) |
| `fallback_no_key` | narrative | No API key; fallback narrative returned | no (skip) |
| `skipped_no_key` | parse | No API key; auto-fill disabled | no (skip) |
| `skipped_empty` | parse | Empty description submitted | no (skip) |

Success rate per operation is computed only over real attempts (`success` + `error` +
`fallback_error`), so skips never dilute the ratio.

## Example entries

Successful auto-fill parse with one unmappable holding:

```json
{"ts": "2026-12-25T17:47:18", "operation": "parse", "input_chars": 412, "ai_enabled": true, "model_used": "gemini-2.5-flash", "attempts": [{"model": "gemini-2.5-flash", "api": "models", "ok": true}], "response_chars": 1873, "status": "success", "risk_profile": "Aggressive", "holdings_detected": 5, "holdings_dropped": 1, "goals_detected": 3, "raw_holdings": 6, "raw_goals": 3, "latency_ms": 4217}
```

Failed parse after all candidate models errored:

```json
{"ts": "2026-12-25T17:52:03", "operation": "parse", "input_chars": 412, "ai_enabled": true, "attempts": [{"model": "gemini-2.5-flash", "api": "models", "ok": false, "error": "429 RESOURCE_EXHAUSTED"}, {"model": "gemini-2.0-flash", "api": "models", "ok": false, "error": "429 RESOURCE_EXHAUSTED"}], "status": "error", "error": "Gemini call failed (429 RESOURCE_EXHAUSTED)", "latency_ms": 981}
```

Skipped parse with no API key:

```json
{"ts": "2026-12-25T17:47:18", "operation": "parse", "input_chars": 56, "ai_enabled": false, "status": "skipped_no_key", "latency_ms": 3049}
```

Successful advisory narrative:

```json
{"ts": "2026-12-25T18:10:44", "operation": "narrative", "ai_enabled": true, "risk_profile": "Moderate", "goals_count": 3, "model_used": "gemini-2.5-flash", "attempts": [{"model": "gemini-2.5-flash", "api": "models", "ok": true}], "status": "success", "output_chars": 3120, "latency_ms": 6530}
```

Narrative that fell back after a timeout:

```json
{"ts": "2026-12-25T18:12:10", "operation": "narrative", "ai_enabled": true, "risk_profile": "Moderate", "goals_count": 3, "status": "fallback_error", "error": "Gemini call failed (HTTPSConnectionPool ... read timed out)", "attempts": [{"model": "gemini-2.5-flash", "api": "models", "ok": false, "error": "read timed out"}], "latency_ms": 30125}
```

## How to inspect the log

- **In the app:** the "Agent Success Log" expander under the AI intake panel in
  `frontend/app.py` shows total calls, per-operation success rates, the most recent
  failure and a recent-calls table.
- **In PowerShell:** `Get-Content data\ai_call_log.jsonl` (add `-Wait` to tail live), or
  prettify one line with `Get-Content data\ai_call_log.jsonl -Tail 1 | ConvertFrom-Json`.
- **Programmatically:** `backend.ai_call_log.read_ai_calls(limit=None)` returns parsed
  records oldest-first; `summarize_ai_calls(limit=None)` returns aggregate counts,
  success rates, the last failure and the newest entries.

## Code reference

- `backend/ai_call_log.py` — writer (`log_ai_call`), reader (`read_ai_calls`) and
  aggregator (`summarize_ai_calls`). All writes/reads swallow `OSError`/JSON errors so
  logging can never take the advisory layer down.
- `backend/llm_advisor.py` — the only writer. `parse_user_input_to_structured()` and
  `generate_investment_narrative()` build the entry and append it in a `finally` block,
  so every outcome (including exceptions) is logged exactly once.
