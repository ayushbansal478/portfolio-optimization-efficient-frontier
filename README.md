# Portfolio Diagnosis & Restructuring Platform

Goal-based wealth advisory and portfolio restructuring app built with a clean separation between **`backend/`** (quant math, diagnostics, optimization) and **`frontend/`** (Streamlit UI & Plotly charts).

## Key Features
- **Current Portfolio Diagnosis:** One blended expected return, volatility, Sharpe ratio, and asset-level risk contribution breakdown.
- **Risk Profile + Goal Horizon Optimization:** SLSQP optimizer combining investor risk appetite (`Conservative`, `Moderate`, `Aggressive`) with inflation-adjusted goal timelines.
- **Gap-First Rebalancing:** Routes new monthly SIP contributions into underweight asset classes first.
- **Monte Carlo Simulation:** Estimates the probability of reaching each goal.
- **Optional AI Advisory Layer:** Gemini (`google-genai`) auto-fills holdings/goals from a plain-English description and writes a personalized explanation of the deterministic outputs. All financial math stays in `backend/`; every LLM call lives in `backend/llm_advisor.py`.

## Accounts, sign-up & sign-in

Both the customer app and the admin dashboard sit behind a login gate
(`frontend/auth.py`, backed by `backend/auth.py`).

- **Sign-up (customers):** full name, email ID, phone number, password, and a
  confirm-password field. If the two passwords do not match, only the password
  fields are cleared — the name, email and phone stay filled so you retry just
  the password. Email and phone must be unused, and passwords need 8+ characters.
- **Sign-in:** identifier (email ID, phone number, or username) plus password.
- **Storage:** accounts live in a SQLite database, `data/users.db`
  (git-ignored). Passwords are stored as salted PBKDF2-SHA256 hashes, never in
  plain text.
- **Admin account:** seeded automatically from `ADMIN_USERNAME` /
  `ADMIN_PASSWORD` in `.env` (defaults to `admin` / `admin123` — the dashboard
  warns until you change it). Sign in with that username and password to open the
  Admin Dashboard, which additionally shows all registered users under the
  **Registered Users** tab.
- Logging out (top-right button on any page or the home page) ends the session.

## Run Locally

```powershell
py -m pip install -r requirements.txt
py -m streamlit run frontend/app.py
```

## Enabling the AI layer (optional)

The app is fully functional without it. To enable AI auto-fill and the personalized narrative:

1. Create your local file from the tracked template: `Copy-Item .env.example .env` (PowerShell) or `cp .env.example .env`.
2. Paste your Gemini key as the `GEMINI_API_KEY` value in `.env`.
3. Optionally set `GEMINI_MODEL` in `.env` to override the default model.

The key is also recognized from any of:

- `GEMINI_API_KEY` environment variable,
- a local `.env` file in the repo root (`GEMINI_API_KEY=...`, loaded by `python-dotenv`; `.env` is git-ignored),
- Streamlit secrets (`.streamlit/secrets.toml` with `GEMINI_API_KEY="..."`).

Without a key, both AI buttons show a clean fallback notice, and the advisory summary falls back to a rules-based narrative built from the same computed numbers.

## Agent success log (AI call auditing)

Every Gemini call made by `backend/llm_advisor.py` (auto-fill parse and the advisory
narrative) is appended as one JSON line to `data/ai_call_log.jsonl`. Each record stores
the timestamp, operation, final status (`success`, `error`, `fallback_no_key`,
`fallback_error`, `skipped_*`), latency in ms, the model that answered (or per-model
attempt errors), and, for parses, how many holdings/goals were detected and how many
holdings were dropped because their category could not be mapped. Prompt and response
bodies are intentionally not logged, since they contain personal portfolio data.

Full details — file location, write behavior, field reference, status semantics and
example records — are documented in [docs/agent_success_log.md](docs/agent_success_log.md).

Ways to inspect it:

- In the app: the **Agent Success Log** expander under the AI intake panel shows total
  calls, per-operation success rates (counting only real attempts — skips such as a
  missing API key are excluded), the most recent failure and a recent-calls table.
- In PowerShell: `Get-Content data\ai_call_log.jsonl`.
- Programmatically: `backend.ai_call_log.summarize_ai_calls()` returns the aggregated
  stats, and `read_ai_calls()` returns the raw records.

The file is git-ignored.
