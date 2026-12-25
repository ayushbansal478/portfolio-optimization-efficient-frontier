"""Market data layer: Long-Term Capital Market Assumptions (CMAs) + optional 10Y yfinance fetch."""

import json
import os
from datetime import datetime
import numpy as np
import pandas as pd

CACHE_PATH = os.path.join("data", "market_stats.json")
CACHE_MAX_AGE_DAYS = 7

ASSET_CLASSES = [
    "Indian Equity (Nifty 50)",
    "US Equity (S&P 500)",
    "Gold",
    "Bonds / Debt",
    "Real Estate (REITs)",
]

TICKERS = {
    "Indian Equity (Nifty 50)": "^NSEI",
    "US Equity (S&P 500)": "^GSPC",
    "Gold": "GLD",
    "Bonds / Debt": "TLT",
    "Real Estate (REITs)": "IYR",
}


def get_default_cmas():
    """Return conservative long-term Capital Market Assumptions (annualized)."""
    expected_returns = pd.Series(
        {
            "Indian Equity (Nifty 50)": 0.12,
            "US Equity (S&P 500)": 0.10,
            "Gold": 0.08,
            "Bonds / Debt": 0.07,
            "Real Estate (REITs)": 0.085,
        }
    )

    vols = np.array([0.16, 0.15, 0.13, 0.06, 0.14])
    corr = np.array(
        [
            [1.00, 0.45, 0.10, -0.05, 0.35],
            [0.45, 1.00, 0.12, -0.08, 0.65],
            [0.10, 0.12, 1.00, 0.25, 0.15],
            [-0.05, -0.08, 0.25, 1.00, 0.10],
            [0.35, 0.65, 0.15, 0.10, 1.00],
        ]
    )
    cov_matrix = pd.DataFrame(
        np.outer(vols, vols) * corr,
        index=ASSET_CLASSES,
        columns=ASSET_CLASSES,
    )
    return expected_returns, cov_matrix, "Long-Term Capital Market Assumptions (Baseline)"


def _load_fresh_cache():
    """Return (expected_returns, cov_matrix, source) from the cache if it is still fresh, else None."""
    if not os.path.exists(CACHE_PATH):
        return None
    try:
        with open(CACHE_PATH, "r") as f:
            cached = json.load(f)
        fetched_at = datetime.fromisoformat(cached["fetched_at"])
    except (KeyError, ValueError, json.JSONDecodeError, OSError):
        # Missing/corrupt timestamp or unparsable cache: treat as stale.
        return None

    age_days = (datetime.now() - fetched_at).total_seconds() / 86400
    if age_days > CACHE_MAX_AGE_DAYS:
        return None

    try:
        expected_returns = pd.Series(cached["expected_returns"])
        cov_matrix = pd.DataFrame(cached["cov_matrix"])
    except (KeyError, TypeError, ValueError):
        return None

    label = (
        f"{cached['source']} [Cached, {age_days:.0f} day(s) old]"
        if "source" in cached
        else f"Live Market Data (10Y yfinance) [Cached, {age_days:.0f} day(s) old]"
    )
    return expected_returns, cov_matrix, label


def fetch_live_market_data(years: int = 10):
    """Fetch 10-year historical prices via yfinance, cache locally, and fall back safely to CMAs."""
    try:
        import yfinance as yf

        end_date = pd.Timestamp.today()
        start_date = end_date - pd.DateOffset(years=years)
        raw = yf.download(
            list(TICKERS.values()),
            start=start_date.strftime("%Y-%m-%d"),
            end=end_date.strftime("%Y-%m-%d"),
            progress=False,
        )["Close"]

        inv_map = {v: k for k, v in TICKERS.items()}
        prices = raw.rename(columns=inv_map)[ASSET_CLASSES].resample("W-FRI").last().dropna()
        log_returns = np.log(prices / prices.shift(1)).dropna()

        expected_returns = log_returns.mean() * 52
        cov_matrix = log_returns.cov() * 52
        source_label = f"Live Market Data (10Y yfinance, updated {datetime.now().strftime('%Y-%m-%d')})"

        os.makedirs(os.path.dirname(CACHE_PATH), exist_ok=True)
        with open(CACHE_PATH, "w") as f:
            json.dump(
                {
                    "fetched_at": datetime.now().isoformat(),
                    "expected_returns": expected_returns.to_dict(),
                    "cov_matrix": cov_matrix.to_dict(),
                    "source": source_label,
                },
                f,
                indent=2,
            )
        return expected_returns, cov_matrix, source_label

    except Exception:
        fresh_cache = _load_fresh_cache()
        if fresh_cache is not None:
            return fresh_cache
        exp_ret, cov_mat, label = get_default_cmas()
        return exp_ret, cov_mat, label + " (Live fetch unavailable, no fresh cache)"
