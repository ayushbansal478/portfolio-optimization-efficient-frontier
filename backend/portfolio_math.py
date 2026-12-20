"""Core Modern Portfolio Theory (MPT) math, current portfolio diagnosis, and risk-profile optimization."""

import numpy as np
import pandas as pd
from scipy.optimize import minimize

RISK_PROFILE_EQUITY_CAPS = {
    "Conservative": 0.25,
    "Moderate": 0.45,
    "Aggressive": 0.65,
}


def portfolio_stats(weights: np.ndarray, expected_returns: pd.Series, cov_matrix: pd.DataFrame, rf: float = 0.05):
    ret = float(np.dot(weights, expected_returns))
    vol = float(np.sqrt(np.dot(weights.T, np.dot(cov_matrix, weights))))
    sharpe = (ret - rf) / vol if vol > 0 else 0.0
    return ret, vol, sharpe


def aggregate_holdings_by_category(holdings_df: pd.DataFrame, asset_classes: list) -> dict:
    """Aggregate a raw holdings table into a {asset_class: total_value_inr} dict.

    Expects columns "Asset Name", "Category", and "Current Value (₹)". Rows with a
    blank asset name or category, NaN values, or categories outside `asset_classes`
    are ignored. Negative amounts are clamped to 0.0. Every asset class in
    `asset_classes` is guaranteed a key, defaulting to 0.0.
    """
    totals = {ac: 0.0 for ac in asset_classes}

    if holdings_df is None or holdings_df.empty:
        return totals

    df = holdings_df.copy()
    for col in ("Asset Name", "Category", "Current Value (₹)"):
        if col not in df.columns:
            df[col] = np.nan

    names = df["Asset Name"].fillna("").astype(str).str.strip()
    categories = df["Category"].fillna("").astype(str).str.strip()
    values = pd.to_numeric(df["Current Value (₹)"], errors="coerce").fillna(0.0).clip(lower=0.0)

    valid = (names != "") & (categories != "") & categories.isin(asset_classes)
    if not valid.any():
        return totals

    sums = values[valid].groupby(categories[valid]).sum()
    for ac in asset_classes:
        if ac in sums.index:
            totals[ac] = float(sums.loc[ac])
    return totals


def diagnose_current_portfolio(
    holdings: dict,
    expected_returns: pd.Series,
    cov_matrix: pd.DataFrame,
    rf: float = 0.05,
):
    """Analyze the user's current holdings: blended return, volatility, Sharpe, and risk contribution."""
    assets = list(expected_returns.index)
    values = np.array([float(holdings.get(a, 0.0)) for a in assets])
    total_value = float(values.sum())

    if total_value <= 0:
        empty = pd.Series(0.0, index=assets)
        return {
            "total_value": 0.0,
            "weights": empty,
            "expected_return": 0.0,
            "volatility": 0.0,
            "sharpe": 0.0,
            "risk_contribution_pct": empty,
            "top_risk_asset": None,
        }

    weights = values / total_value
    ret, vol, sharpe = portfolio_stats(weights, expected_returns, cov_matrix, rf)

    # Marginal risk contribution (% of total portfolio volatility)
    cov_np = cov_matrix.loc[assets, assets].values
    mrc = cov_np @ weights
    rc = (weights * mrc) / vol if vol > 0 else np.zeros_like(weights)
    rc_pct = pd.Series(rc / rc.sum() * 100.0 if rc.sum() > 0 else 0.0, index=assets)

    return {
        "total_value": total_value,
        "weights": pd.Series(weights, index=assets),
        "expected_return": ret,
        "volatility": vol,
        "sharpe": sharpe,
        "risk_contribution_pct": rc_pct.round(2),
        "top_risk_asset": str(rc_pct.idxmax()),
    }


def optimize_for_horizon(
    expected_returns: pd.Series,
    cov_matrix: pd.DataFrame,
    horizon_years: int,
    risk_profile: str = "Moderate",
    rf: float = 0.05,
):
    """Optimize portfolio weights using SLSQP with BOTH horizon and investor risk-profile bounds."""
    assets = list(expected_returns.index)
    n = len(assets)
    init_w = np.array([1.0 / n] * n)
    profile_eq_cap = RISK_PROFILE_EQUITY_CAPS.get(risk_profile, 0.45)

    if horizon_years <= 3:
        # Short-term: capital preservation regardless of risk appetite
        eq_cap = min(0.15, profile_eq_cap)
        bounds = tuple(
            (0.0, eq_cap) if "Equity" in a else ((0.40, 0.85) if "Bond" in a else (0.0, 0.25))
            for a in assets
        )
        objective = lambda w: portfolio_stats(w, expected_returns, cov_matrix, rf)[1]
    elif horizon_years <= 7:
        # Medium-term: balanced hybrid capped by risk profile
        eq_cap = min(0.40, profile_eq_cap)
        bounds = tuple(
            (0.05, eq_cap) if "Equity" in a else ((0.15, 0.55) if "Bond" in a else (0.0, 0.25))
            for a in assets
        )
        objective = lambda w: -portfolio_stats(w, expected_returns, cov_matrix, rf)[2]
    else:
        # Long-term: growth-oriented, still respecting conservative/moderate equity caps
        eq_cap = profile_eq_cap
        bounds = tuple(
            (0.05, eq_cap) if "Equity" in a else ((0.05, 0.35) if "Bond" in a else (0.0, 0.25))
            for a in assets
        )
        objective = lambda w: -portfolio_stats(w, expected_returns, cov_matrix, rf)[2]

    constraints = ({"type": "eq", "fun": lambda w: np.sum(w) - 1.0},)
    res = minimize(objective, init_w, method="SLSQP", bounds=bounds, constraints=constraints)
    weights = pd.Series(res.x, index=assets)
    ret, vol, sharpe = portfolio_stats(res.x, expected_returns, cov_matrix, rf)
    return weights, ret, vol, sharpe
