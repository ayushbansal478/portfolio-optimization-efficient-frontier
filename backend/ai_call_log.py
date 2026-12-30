"""Append-only JSONL log of every AI (Gemini) call, plus summarization helpers.

backend/llm_advisor.py is the only module that talks to an LLM, and it is also
the only writer here: every call to parse_user_input_to_structured() or
generate_investment_narrative() appends one structured record to
data/ai_call_log.jsonl describing whether the agent succeeded, which model
answered, how long it took and (for parses) how much usable data it extracted.

Records also carry a `user_id`: the numeric id of the signed-in account from
data/users.db. That id is the ONLY identity ever written to the log — names,
emails, phones and prompt/response bodies stay out on purpose. Older records
without a user_id aggregate under the "anonymous" key.

Logging must never break the app: all writes and reads swallow OSError/json
failures and degrade to "no log" behavior. Prompt and response bodies are
deliberately NOT logged (they can contain the user's private portfolio data);
only counts, statuses and error strings are stored.
"""

from __future__ import annotations

import json
import os
from datetime import datetime

_LOG_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
LOG_PATH = os.path.join(_LOG_DIR, "ai_call_log.jsonl")

# Statuses that mean "the Gemini call was really attempted".
_ATTEMPTED_STATUSES = {"success", "error", "fallback_error"}
_FAILED_STATUSES = {"error", "fallback_error"}
_TRUNCATE = 300


def log_ai_call(entry: dict | None) -> None:
    """Append one structured record to the JSONL call log. Never raises."""
    record = {"ts": datetime.now().isoformat(timespec="seconds")}
    for key, value in (entry or {}).items():
        if isinstance(value, str) and len(value) > _TRUNCATE:
            value = value[:_TRUNCATE]
        record[str(key)] = value
    try:
        os.makedirs(_LOG_DIR, exist_ok=True)
        with open(LOG_PATH, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
    except (OSError, TypeError, ValueError):
        pass  # Observability must never take the advisory layer down.


def read_ai_calls(limit: int | None = None) -> list[dict]:
    """Return logged calls in chronological order (oldest first), newest `limit` kept."""
    if not os.path.exists(LOG_PATH):
        return []
    calls: list[dict] = []
    try:
        with open(LOG_PATH, "r", encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                try:
                    calls.append(json.loads(line))
                except json.JSONDecodeError:
                    continue  # Skip corrupt lines rather than failing the report.
    except OSError:
        return []
    return calls[-limit:] if limit else calls


_ANONYMOUS = "anonymous"


def _user_key(call: dict) -> str:
    """Map a log record's user_id to a stable aggregation key."""
    raw = call.get("user_id")
    if raw is None or str(raw).strip() in ("", "None"):
        return _ANONYMOUS
    return str(raw).strip()


def summarize_ai_calls(limit: int | None = None) -> dict:
    """Aggregate the call log into per-operation and per-user success/failure counts.

    success_rate counts real attempts only: statuses 'success', 'error' and
    'fallback_error'. Skips (no API key, empty input) are reported separately
    so they never dilute the agent's true success ratio.
    """
    calls = read_ai_calls(limit=limit)
    by_operation: dict[str, dict] = {}
    by_user: dict[str, dict] = {}
    for call in calls:
        operation = str(call.get("operation", "unknown"))
        status = str(call.get("status", "unknown"))
        bucket = by_operation.setdefault(
            operation, {"total": 0, "success": 0, "failed": 0, "skipped": 0, "attempted": 0}
        )
        user_bucket = by_user.setdefault(
            _user_key(call), {"total": 0, "success": 0, "failed": 0, "skipped": 0}
        )
        for counts in (bucket, user_bucket):
            counts["total"] += 1
            if status == "success":
                counts["success"] += 1
            if status in _FAILED_STATUSES:
                counts["failed"] += 1
            if status in _ATTEMPTED_STATUSES:
                counts["attempted"] = counts.get("attempted", 0) + 1
            else:
                counts["skipped"] += 1
    for bucket in by_operation.values():
        attempted = bucket["attempted"]
        bucket["success_rate"] = round(bucket["success"] / attempted, 4) if attempted else None

    last_error = None
    for call in reversed(calls):
        if str(call.get("status")) in _FAILED_STATUSES:
            last_error = call
            break

    return {
        "log_path": LOG_PATH,
        "exists": os.path.exists(LOG_PATH),
        "total_calls": len(calls),
        "by_operation": by_operation,
        "by_user": by_user,
        "last_error": last_error,
        "recent": list(reversed(calls[-10:])),  # newest first for display
    }
