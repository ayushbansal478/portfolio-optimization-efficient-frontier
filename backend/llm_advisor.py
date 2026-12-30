"""Optional Gemini (google-genai) advisory layer — the ONLY module that talks to an LLM.

All financial math stays deterministic inside backend/portfolio_math.py,
backend/goal_engine.py and backend/rebalancer.py. This module never recomputes
numbers: it turns free-text user input into structured rows for the editors, and
formats the exact outputs of the deterministic engine into an LLM prompt so the
model can write a plain-English explanation. Every LLM/network call, key lookup
and fallback lives here so frontend/app.py stays pure UI.

The Gemini API key is resolved in order: GEMINI_API_KEY / GOOGLE_API_KEY
environment variables (a local .env is loaded when python-dotenv is available),
then Streamlit secrets (GEMINI_API_KEY). With no key, both public functions
return clean, informative fallbacks so the app never crashes.
"""

from __future__ import annotations

import json
import os
import re
import time
from datetime import date
from typing import Any

try:  # Call-log lives in the sibling backend module regardless of import style.
    from backend.ai_call_log import log_ai_call
except ImportError:  # pragma: no cover - direct module execution
    from .ai_call_log import log_ai_call

try:  # Optional convenience: load a local .env if python-dotenv is installed.
    from dotenv import load_dotenv

    load_dotenv()
except Exception:  # pragma: no cover - dotenv is strictly optional
    pass

RISK_PROFILES = ["Conservative", "Moderate", "Aggressive"]
DEFAULT_MODEL = os.environ.get("GEMINI_MODEL", "").strip() or "gemini-2.5-flash"
_FALLBACK_MODELS = ["gemini-2.0-flash", "gemini-1.5-flash"]

HOLDING_COLUMNS = ["Asset Name", "Category", "Current Value (₹)"]
GOAL_COLUMNS = ["Goal", "Today's Cost (₹)", "Target Year", "Inflation (%)"]

DISCLAIMER = (
    "Disclaimer: This advisory summary is AI-generated for educational and illustrative "
    "modeling purposes only. It is not certified financial advice, and the projections come "
    "from simplifying assumptions rather than guaranteed outcomes. Please consult a "
    "SEBI-registered investment adviser before acting on any recommendation."
)

# Substring hints used to map free-form LLM categories onto the app's asset classes.
_CLASS_SYNONYMS = {
    "Indian Equity (Nifty 50)": [
        "indian equity", "nifty", "sensex", "nse", "indian stock", "domestic equity",
        "flexi cap", "flexicap", "multi cap", "large cap", "mid cap", "small cap", "elss",
        "direct stock", "equity fund",
    ],
    "US Equity (S&P 500)": [
        "us equity", "u.s. equity", "usa equity", "american equity", "us stock", "u.s. stock",
        "s&p", "s&p 500", "sp 500", "sp500", "nasdaq", "n100", "us index", "overseas equity",
    ],
    "Gold": ["gold", "sgb", "sovereign gold", "gold etf", "metal"],
    "Bonds / Debt": [
        "bond", "debt", "fixed income", "fixed deposit", "fd", "ppf", "provident",
        "liquid", "ultra short", "short duration", "g-sec", "government securit", "treasury",
    ],
    "Real Estate (REITs)": ["real estate", "reit", "invit", "property"],
}

# Short signals that must match as standalone words, never as substrings of other words.
_US_EQUITY_SIGNALS = [
    "us", "u.s.", "usa", "us equity", "us stock", "us fund", "us index", "us large",
    "s&p", "sp500", "s&p 500", "nasdaq", "n100",
]


def _signal_in(signal: str, padded_lower: str) -> bool:
    """Match a synonym inside padded lowercase text, token-bounded for short signals."""
    core = signal.strip().lower()
    if not core:
        return False
    if len(core) <= 4:
        return re.search(r"(?<![a-z])" + re.escape(core) + r"(?![a-z])", padded_lower) is not None
    return core in padded_lower


# ---------------------------------------------------------------------------
# Key / client handling
# ---------------------------------------------------------------------------

def _load_api_key() -> str | None:
    for var in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
        value = os.environ.get(var)
        if value and value.strip():
            return value.strip()
    try:  # Streamlit secrets (only meaningful when running under Streamlit).
        import streamlit as st

        value = st.secrets.get("GEMINI_API_KEY")
        if value and str(value).strip():
            return str(value).strip()
    except Exception:
        pass
    return None


def is_ai_enabled() -> bool:
    """True when a Gemini API key is resolvable, so the UI can hint accordingly."""
    return bool(_load_api_key())


def _model_candidates() -> list[str]:
    candidates = [DEFAULT_MODEL]
    for model in _FALLBACK_MODELS:
        if model not in candidates:
            candidates.append(model)
    return candidates


def _call_models_api(client: Any, model: str, prompt: str, schema: dict | None, temperature: float) -> str:
    from google.genai import types

    config = types.GenerateContentConfig(temperature=temperature)
    if schema is not None:
        config.response_mime_type = "application/json"
        config.response_schema = schema
    response = client.models.generate_content(model=model, contents=prompt, config=config)
    return (getattr(response, "text", None) or "").strip()


def _call_interactions_api(client: Any, model: str, prompt: str, schema: dict | None) -> str:
    """Newer google-genai surface (client.interactions.create) used as a fallback."""
    response_format = {"type": "text"}
    if schema is not None:
        response_format.update({"mime_type": "application/json", "schema": schema})
    interaction = client.interactions.create(
        model=model, input=prompt, response_format=response_format
    )
    return (getattr(interaction, "output_text", None) or "").strip()


def _generate_text(prompt: str, schema: dict | None = None, temperature: float = 0.3) -> tuple[str, dict]:
    """Single place where the Gemini API is contacted.

    Returns (text, meta) where meta records which candidate model answered and
    every per-model attempt outcome. Raises RuntimeError on any failure; the
    exception carries the attempt list as `.attempts` for call logging.
    """
    api_key = _load_api_key()
    if not api_key:
        raise RuntimeError("no GEMINI_API_KEY configured")

    try:
        from google import genai
    except Exception as exc:  # SDK not installed.
        raise RuntimeError(f"google-genai SDK unavailable ({exc})") from exc

    client = genai.Client(api_key=api_key)
    attempts: list[dict] = []
    last_error: Exception | None = None
    for model in _model_candidates():
        try:
            text = _call_models_api(client, model, prompt, schema, temperature)
            attempts.append({"model": model, "api": "models", "ok": bool(text)})
            if text:
                return text, {"model_used": model, "attempts": attempts}
            last_error = RuntimeError(f"empty response from model {model}")
        except AttributeError:
            try:  # SDK exposes only the newer interactions API.
                text = _call_interactions_api(client, model, prompt, schema)
                attempts.append({"model": model, "api": "interactions", "ok": bool(text)})
                if text:
                    return text, {"model_used": model, "attempts": attempts}
                last_error = RuntimeError(f"empty response from model {model}")
            except Exception as exc:
                attempts.append({"model": model, "api": "interactions", "ok": False, "error": str(exc)})
                last_error = exc
        except Exception as exc:
            attempts.append({"model": model, "api": "models", "ok": False, "error": str(exc)})
            last_error = exc
    failure = RuntimeError(f"Gemini call failed ({last_error})")
    failure.attempts = attempts  # type: ignore[attr-defined]
    raise failure


def _extract_json(text: str) -> dict:
    cleaned = (text or "").strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`").strip()
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:].strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start >= 0 and end > start:
            return json.loads(cleaned[start : end + 1])
        raise


# ---------------------------------------------------------------------------
# Asset-class mapping and normalization helpers
# ---------------------------------------------------------------------------

def _match_asset_class(raw: Any, asset_classes: list[str]) -> str | None:
    """Map a free-form category string STRICTLY onto one of `asset_classes`."""
    if raw is None:
        return None
    text_value = str(raw).strip()
    if not text_value:
        return None

    for asset_class in asset_classes:  # exact, then case-insensitive
        if text_value == asset_class or text_value.lower() == asset_class.lower():
            return asset_class

    padded = " " + text_value.lower() + " "

    # US equity is the most specific equity variant; claim it before generic equity words
    # like "large cap fund" can pull the match toward domestic equity.
    us_equity_classes = [ac for ac in asset_classes if "equity" in ac.lower() and "us" in ac.lower()]
    if us_equity_classes and any(_signal_in(s, padded) for s in _US_EQUITY_SIGNALS):
        return us_equity_classes[0]

    matched: list[str] = []
    for asset_class in asset_classes:
        synonyms = _CLASS_SYNONYMS.get(asset_class, [])
        if any(_signal_in(s, padded) for s in synonyms):
            matched.append(asset_class)
    if len(matched) == 1:
        return matched[0]
    if len(matched) > 1:
        for asset_class in matched:  # prefer the first class whose canonical tokens overlap
            token = asset_class.split("(")[0].strip().lower()
            if token and _signal_in(token, padded):
                return asset_class
        return matched[0]

    # Generic token overlap with the canonical class name (e.g. "equity" -> Indian Equity).
    for asset_class in asset_classes:
        canonical = asset_class.split("(")[0].strip().lower()
        if canonical and canonical in padded:
            return asset_class
    for token in ("equity", "stock", "share"):
        if _signal_in(token, padded):
            for asset_class in asset_classes:
                if "equity" in asset_class.lower() and "us" not in asset_class.lower():
                    return asset_class
    return None


def _coerce_float(value: Any, default: float = 0.0, minimum: float = 0.0, maximum: float | None = None) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    if number != number:  # NaN guard
        return default
    number = max(minimum, number)
    if maximum is not None:
        number = min(maximum, number)
    return number


def _normalize_parsed(data: dict, asset_classes: list[str]) -> dict:
    risk_profile = str(data.get("risk_profile") or "Moderate").strip().capitalize()
    if risk_profile not in RISK_PROFILES:
        risk_profile = "Moderate"

    holdings: list[dict] = []
    dropped: list[str] = []
    for row in data.get("holdings") or []:
        if not isinstance(row, dict):
            continue
        name = str(row.get("Asset Name") or "").strip()
        category = _match_asset_class(row.get("Category"), asset_classes)
        value = _coerce_float(row.get("Current Value (₹)"))
        if not name:
            continue
        if category is None:
            dropped.append(name)
            continue
        holdings.append({"Asset Name": name, "Category": category, "Current Value (₹)": value})

    current_year = date.today().year
    goals: list[dict] = []
    for row in data.get("goals") or []:
        if not isinstance(row, dict):
            continue
        name = str(row.get("Goal") or "").strip()
        if not name:
            continue
        try:
            target_year = int(float(row.get("Target Year")))
        except (TypeError, ValueError):
            target_year = current_year + 5
        if target_year < current_year or target_year > current_year + 60:
            target_year = current_year + 5
        goals.append(
            {
                "Goal": name,
                "Today's Cost (₹)": _coerce_float(row.get("Today's Cost (₹)")),
                "Target Year": target_year,
                "Inflation (%)": _coerce_float(row.get("Inflation (%)"), default=6.0, minimum=0.0, maximum=30.0),
            }
        )

    notices = []
    if dropped:
        notices.append(
            "Skipped holding(s) whose category could not be mapped to a modeled asset class: "
            + ", ".join(dropped)
            + ". Re-map them manually in Tab 1."
        )
    if not holdings:
        notices.append("The AI could not detect any holdings; enter them manually in Tab 1.")
    if not goals:
        notices.append("The AI could not detect any goals; add them in Tab 2.")

    return {
        "risk_profile": risk_profile,
        "holdings": holdings,
        "goals": goals,
        "dropped": dropped,
        "raw_holdings": len(data.get("holdings") or []),
        "raw_goals": len(data.get("goals") or []),
        "notice": "\n\n".join(notices) if notices else None,
    }


# ---------------------------------------------------------------------------
# Public API 1: free text -> structured editor rows
# ---------------------------------------------------------------------------

def _build_parse_schema(asset_classes: list[str]) -> dict:
    return {
        "type": "OBJECT",
        "properties": {
            "risk_profile": {"type": "STRING", "enum": list(RISK_PROFILES)},
            "holdings": {
                "type": "ARRAY",
                "items": {
                    "type": "OBJECT",
                    "properties": {
                        "Asset Name": {"type": "STRING"},
                        "Category": {"type": "STRING", "enum": list(asset_classes)},
                        "Current Value (₹)": {"type": "NUMBER"},
                    },
                    "required": ["Asset Name", "Category", "Current Value (₹)"],
                },
            },
            "goals": {
                "type": "ARRAY",
                "items": {
                    "type": "OBJECT",
                    "properties": {
                        "Goal": {"type": "STRING"},
                        "Today's Cost (₹)": {"type": "NUMBER"},
                        "Target Year": {"type": "INTEGER"},
                        "Inflation (%)": {"type": "NUMBER"},
                    },
                    "required": ["Goal", "Today's Cost (₹)", "Target Year", "Inflation (%)"],
                },
            },
        },
        "required": ["risk_profile", "holdings", "goals"],
    }


def _build_parse_prompt(user_text: str, asset_classes: list[str]) -> str:
    current_year = date.today().year
    return f"""You are a strict structured-data extraction engine for an Indian goal-based
portfolio advisory app. Convert the DESCRIPTION below into JSON that exactly matches
the required schema.

Extraction rules:
- risk_profile: exactly one of Conservative, Moderate, Aggressive. Infer from the user's
  wording about risk appetite, time horizon and drawdown tolerance; when unclear choose Moderate.
- holdings: one entry per distinct holding mentioned. "Category" MUST be chosen from the
  ALLOWED ASSET CLASSES list only — never invent categories. Typical mappings: Indian stocks,
  Indian equity mutual funds, ELSS, flexi-cap/large-cap funds -> the Indian equity class;
  US stocks or US index ETFs/feeder funds -> the US equity class; gold ETFs, Sovereign Gold
  Bonds, physical gold -> Gold; PPF, EPF, fixed deposits, debt/liquid funds, G-Secs -> the
  bonds/debt class; REITs/InvITs or property holdings -> the real-estate class. Use the full
  class string verbatim as the value.
- Indian number words must be converted to absolute rupees: 1 lakh = 100000, 1 crore = 10000000.
  All amounts are plain non-negative rupee numbers with no symbols or units.
- goals: one entry per goal mentioned (house down payment, education, retirement, car, travel,
  wedding, emergency fund, etc.). "Today's Cost (₹)" is the goal's cost in today's rupees after
  lakh/crore conversion. "Target Year" is an absolute calendar year; if the user says
  "in N years", compute {current_year} + N. "Inflation (%)" is the assumed annual education/
  medical/general inflation — default 6.0, use 8-10 for education or medical goals.
- Only extract what the description states or clearly implies. Never invent holdings, amounts
  or goals. Omit anything ambiguous rather than guessing.

ALLOWED ASSET CLASSES: {asset_classes}
CURRENT YEAR: {current_year}

DESCRIPTION:
\"\"\"{user_text}\"\"\"
"""


def parse_user_input_to_structured(
    user_text: str, asset_classes: list[str], user_id: int | str | None = None
) -> dict:
    """Parse a plain-English portfolio/goal description into editor-ready rows.

    Returns {"risk_profile": str, "holdings": list[dict], "goals": list[dict], "notice": str|None}.
    Holdings rows use the exact Tab 1 editor columns; goals rows the Tab 2 columns.
    Never raises: on missing key, network or parse failure it returns empty rows
    plus a human-readable notice the UI can display. Every outcome is appended to
    the AI call log (data/ai_call_log.jsonl) with status, latency, model attempts
    and extraction counts so the agent's success rate can be audited later.
    `user_id` is the signed-in account's numeric id (frontend session) and is
    logged as the only per-call identity marker — names, emails and phones are
    never written to the log.
    """
    fallback = {"risk_profile": "Moderate", "holdings": [], "goals": [], "notice": None}
    text = (user_text or "").strip()
    started = time.perf_counter()
    entry: dict[str, Any] = {
        "operation": "parse",
        "input_chars": len(text),
        "ai_enabled": is_ai_enabled(),
        "user_id": user_id,
    }
    try:
        if not text:
            entry["status"] = "skipped_empty"
            return {**fallback, "notice": "Describe your portfolio and goals above, then click Auto-Fill again."}
        if not entry["ai_enabled"]:
            entry["status"] = "skipped_no_key"
            return {
                **fallback,
                "notice": (
                    "AI auto-fill is disabled: no GEMINI_API_KEY was found. Set it as an environment "
                    "variable, in a local .env file, or in Streamlit secrets to enable this feature. "
                    "You can still fill Tab 1 and Tab 2 manually."
                ),
            }
        try:
            raw, call_meta = _generate_text(
                _build_parse_prompt(text, asset_classes),
                schema=_build_parse_schema(asset_classes),
                temperature=0.1,
            )
            entry.update(
                model_used=call_meta.get("model_used"),
                attempts=call_meta.get("attempts"),
                response_chars=len(raw),
            )
            data = _extract_json(raw)
        except Exception as exc:
            entry["status"] = "error"
            entry["error"] = str(exc)
            entry["attempts"] = getattr(exc, "attempts", None)
            return {
                **fallback,
                "notice": f"AI auto-fill could not complete ({exc}). Please fill Tab 1 and Tab 2 manually.",
            }
        if not isinstance(data, dict):
            entry["status"] = "error"
            entry["error"] = "non-object JSON payload"
            return {**fallback, "notice": "AI auto-fill returned an unexpected response; please fill the tabs manually."}
        result = _normalize_parsed(data, asset_classes)
        entry.update(
            status="success",
            risk_profile=result["risk_profile"],
            holdings_detected=len(result["holdings"]),
            holdings_dropped=len(result["dropped"]),
            goals_detected=len(result["goals"]),
            raw_holdings=result["raw_holdings"],
            raw_goals=result["raw_goals"],
        )
        return result
    finally:
        entry["latency_ms"] = round((time.perf_counter() - started) * 1000.0)
        log_ai_call(entry)


# ---------------------------------------------------------------------------
# Public API 2: engine outputs -> plain-English narrative
# ---------------------------------------------------------------------------

def _plain(value: Any) -> Any:
    """Recursively convert numpy/pandas scalars into JSON-safe Python values."""
    if isinstance(value, dict):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    if hasattr(value, "item"):  # numpy scalar
        try:
            return value.item()
        except Exception:
            pass
    return value


def _series_items(series: Any) -> dict:
    """Safely iterate pandas Series / dict / None into a plain dict of items."""
    if series is None:
        return {}
    if hasattr(series, "items"):
        try:
            return {str(k): v for k, v in series.items()}
        except Exception:
            pass
    if hasattr(series, "keys"):
        return {str(k): series[k] for k in series.keys()}
    return {}


def _weights_pct(series: Any) -> dict:
    return {k: round(float(v) * 100.0, 2) for k, v in _series_items(series).items()}


def _values_pct(series: Any) -> dict:
    return {k: round(float(v), 2) for k, v in _series_items(series).items()}


def _build_context_snapshot(diagnosis: dict, goals_summary: list, rebal_df, risk_profile: str) -> dict:
    """Serialize the EXACT engine outputs (no recomputation) for the prompt/fallback text."""
    diagnosis = diagnosis or {}
    rebalance_records: list[dict] = []
    if rebal_df is not None and hasattr(rebal_df, "iterrows"):
        for index, row in rebal_df.iterrows():
            record = {"Asset Class": str(index)}
            for column in rebal_df.columns:
                try:
                    record[str(column)] = round(float(row[column]), 1)
                except (TypeError, ValueError):
                    record[str(column)] = row[column]
            rebalance_records.append(record)

    return {
        "risk_profile": risk_profile,
        "current_diagnosis": {
            "total_value_inr": round(float(diagnosis.get("total_value", 0.0) or 0.0), 0),
            "current_weights_pct": _weights_pct(diagnosis.get("weights")),
            "blended_expected_return_pct": round(float(diagnosis.get("expected_return", 0.0) or 0.0) * 100.0, 2),
            "annual_volatility_pct": round(float(diagnosis.get("volatility", 0.0) or 0.0) * 100.0, 2),
            "sharpe_ratio": round(float(diagnosis.get("sharpe", 0.0) or 0.0), 2),
            "risk_contribution_pct": _values_pct(diagnosis.get("risk_contribution_pct")),
            "top_risk_asset": diagnosis.get("top_risk_asset"),
        },
        "goals": _plain(list(goals_summary or [])),
        "rebalance_plan": rebalance_records,
    }


def _instrument_hint(asset_class: str) -> str:
    lowered = asset_class.lower()
    if "us" in lowered and "equity" in lowered:
        return "S&P 500 / Nasdaq 100 index ETFs or feeder funds listed on Indian exchanges"
    if "equity" in lowered:
        return "Nifty 50 / Sensex index funds or ETFs and flexi-cap/large-cap mutual funds (direct plans)"
    if "gold" in lowered:
        return "Gold ETFs, Sovereign Gold Bonds (SGBs) or gold savings funds"
    if "bond" in lowered or "debt" in lowered:
        return (
            "short-duration debt or liquid funds for near-term goals, and G-Secs / long-duration "
            "debt funds (or PPF/FDs) for longer lock-ins"
        )
    if "real estate" in lowered or "reit" in lowered:
        return "listed REITs (e.g., Embassy, Mindspace, Brookfield) and InvITs for liquid, fractional exposure"
    return "diversified, low-cost instruments in this asset class"


def _build_narrative_prompt(snapshot: dict) -> str:
    payload = json.dumps(snapshot, indent=2, ensure_ascii=False)
    return f"""You are a fee-only Indian financial educator writing a personalized explanation
for a retail investor. You are given the investor's computed portfolio diagnosis, goal plan
and rebalancing plan as JSON below. These numbers were produced by a deterministic portfolio
engine and are authoritative.

STRICT RULES:
- Use ONLY the numbers supplied in the JSON. Never recompute, recalculate, re-derive or invent
  any figure; you may round values for readability and must not contradict them.
- The rebalance plan's suggested SIP split is already gap-optimized; explain it, do not change it.

Write plain-English markdown with exactly these sections:
1. "## What your current portfolio says" — total invested, blended expected return, volatility
   and Sharpe ratio, plus where the risk is concentrated (use risk_contribution_pct and
   top_risk_asset) and what that concentration means in simple terms.
2. "## What the plan recommends for your goals" — walk through each goal: its horizon, inflation-
   adjusted future value, the required monthly SIP, and why a {snapshot.get('risk_profile')}
   investor with that horizon gets the recommended equity/debt/gold mix. Mention short horizons
   favour capital preservation and long horizons favour growth.
3. "## Suitable Indian instruments for each allocation" — for every asset class with a positive
   target weight in the rebalance plan, name suitable instrument categories available in India
   (Indian equity: Nifty 50 index funds / flexi-cap MFs; US equity: S&P 500 or Nasdaq ETFs/feeder
   funds; gold: Gold ETFs / SGBs; bonds/debt: short-duration or liquid funds for short horizons,
   G-Secs for longer ones; real estate: listed REITs/InvITs), tailored to that goal's horizon.
4. "## Where your monthly SIP should go" — summarize the suggested SIP routing from the
   rebalance plan and note which asset classes are currently overweight versus underweight.
5. End with a short disclaimer sentence stating this is educational modeling output, not
   certified financial advice.

Keep the whole answer under 500 words, warm but precise, second person ("you"), no tables.

COMPUTED PORTFOLIO DATA (authoritative, do not modify):
{payload}
"""


def _fallback_narrative(snapshot: dict) -> str:
    """Deterministic template narrative built ONLY from the supplied engine numbers."""
    diag = snapshot["current_diagnosis"]
    lines = [
        "## Advisory Summary (offline fallback)",
        "",
        "No GEMINI_API_KEY is configured, so here is a rules-based summary of the exact numbers "
        "computed by the deterministic engine.",
        "",
        "### Your current portfolio",
        (
            f"- Total invested: ₹{diag['total_value_inr']:,.0f} with a blended expected return of "
            f"{diag['blended_expected_return_pct']:.2f}% and annual volatility of {diag['annual_volatility_pct']:.2f}% "
            f"(Sharpe {diag['sharpe_ratio']:.2f})."
        ),
    ]
    if diag.get("top_risk_asset"):
        top = diag["top_risk_asset"]
        top_share = (diag.get("risk_contribution_pct") or {}).get(top)
        if top_share is not None:
            lines.append(
                f"- Risk is concentrated in **{top}**, which drives {top_share:.1f}% of total portfolio "
                "volatility even where its rupee weight is smaller."
            )
    weights = diag.get("current_weights_pct") or {}
    held = [f"{name} {weight:.1f}%" for name, weight in weights.items() if weight > 0]
    if held:
        lines.append("- Current allocation: " + "; ".join(held) + ".")

    lines += ["", "### Goals and the recommended path"]
    for goal in snapshot.get("goals") or []:
        lines.append(
            f"- **{goal.get('Goal', 'Goal')}** ({goal.get('Years', '?')} years away): inflation-adjusted "
            f"target ₹{float(goal.get('Future Value (₹)', 0.0)):,.0f}, expected portfolio return "
            f"{float(goal.get('Exp. Return (%)', 0.0)):.2f}% at {float(goal.get('Exp. Risk (%)', 0.0)):.2f}% risk, "
            f"needing about ₹{float(goal.get('Required SIP (₹/mo)', 0.0)):,.0f} per month."
        )

    lines += ["", "### Where your monthly SIP should go"]
    for record in snapshot.get("rebalance_plan") or []:
        gap = float(record.get("Gap %", 0.0))
        direction = "underweight (top up)" if gap > 0 else "overweight (no fresh SIP needed)"
        lines.append(
            f"- **{record.get('Asset Class', '?')}**: current {float(record.get('Current %', 0.0)):.1f}% vs target "
            f"{float(record.get('Target %', 0.0)):.1f}% ({direction}); suggested SIP "
            f"₹{float(record.get('Suggested Monthly SIP (₹)', 0.0)):,.0f}/month. Suitable instruments: "
            f"{_instrument_hint(str(record.get('Asset Class', '')))}."
        )

    lines += ["", "### Suitable instruments for the target allocation"]
    for record in snapshot.get("rebalance_plan") or []:
        if float(record.get("Target %", 0.0)) > 0:
            lines.append(
                f"- **{record.get('Asset Class', '?')}** (target {float(record.get('Target %', 0.0)):.1f}%): "
                f"{_instrument_hint(str(record.get('Asset Class', '')))}."
            )
    horizons = [float(g.get("Years", 0) or 0) for g in snapshot.get("goals") or []]
    if horizons:
        if min(horizons) <= 3:
            lines.append("- For goals within about 3 years, keep the bond/debt share in liquid or "
                         "short-duration instruments rather than equity.")
        if max(horizons) >= 8:
            lines.append("- For goals more than 7 years away, let the equity share compound via "
                         "index/flexi-cap SIPs and rebalance annually.")

    lines += ["", DISCLAIMER]
    return "\n".join(lines)


def generate_investment_narrative(
    diagnosis: dict, goals_summary: list, rebal_df, risk_profile: str, user_id: int | str | None = None
) -> str:
    """Explain the engine's exact outputs in plain English via Gemini.

    from backend.portfolio_math.diagnose_current_portfolio,
    `goals_summary` the per-goal summary rows built in Tab 3, and `rebal_df` the DataFrame
    from backend.rebalancer.compute_rebalance_plan. No math is recomputed here. Returns a
    markdown narrative; on missing key or any API failure it returns a deterministic
    template built from the same numbers instead of raising. Every outcome (Gemini-written
    vs fallback, latency, model) is appended to the AI call log for success auditing,
    tagged with `user_id` so usage can be attributed to an account without logging any
    personal data.
    """
    started = time.perf_counter()
    entry: dict[str, Any] = {
        "operation": "narrative",
        "ai_enabled": is_ai_enabled(),
        "user_id": user_id,
        "risk_profile": risk_profile,
        "goals_count": len(list(goals_summary or [])),
    }
    try:
        snapshot = _build_context_snapshot(diagnosis, goals_summary, rebal_df, risk_profile)
        if not entry["ai_enabled"]:
            entry["status"] = "fallback_no_key"
            return _fallback_narrative(snapshot)
        try:
            text, call_meta = _generate_text(_build_narrative_prompt(snapshot), schema=None, temperature=0.4)
            entry.update(model_used=call_meta.get("model_used"), attempts=call_meta.get("attempts"))
            text = text.strip()
        except Exception as exc:
            entry["status"] = "fallback_error"
            entry["error"] = str(exc)
            entry["attempts"] = getattr(exc, "attempts", None)
            return (
                _fallback_narrative(snapshot)
                + f"\n\n*(The Gemini-backed personalized explanation could not be generated: {exc}.)*"
            )
        lowered = text.lower()
        if "disclaimer" not in lowered and "educational" not in lowered:
            text += "\n\n" + DISCLAIMER
        entry["status"] = "success"
        entry["output_chars"] = len(text)
        return text
    finally:
        entry["latency_ms"] = round((time.perf_counter() - started) * 1000.0)
        log_ai_call(entry)
