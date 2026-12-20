"""Core Modern Portfolio Theory (MPT) optimizer with goal-horizon constraints."""

import numpy as np
import pandas as pd
from scipy.optimize import minimize


def portfolio_stats(weights: np.ndarray, expected_returns: pd.Series, cov_matrix: pd.DataFrame, rf: float = 0.05):
    ret = float(np.dot(weights, expected_returns))
    vol = float(np.sqrt(np.dot(weights.T, np.dot(cov_matrix, weights))))
    sharpe = (ret - rf) / vol if vol > 0 else 0.0
    return ret, vol, sharpe


def optimize_for_horizon(
    expected_returns: pd.Series,
    cov_matrix: pd.DataFrame,
    horizon_years: int,
    rf: float = 0.05,
):
    """Optimize portfolio weights using SLSQP with horizon-based equity bounds."""
    assets = list(expected_returns.index)
    n = len(assets)
    init_w = np.array([1.0 / n] * n)

    if horizon_years <= 3:
        # Short-term: capital preservation (low equity, high debt)
        bounds = tuple(
            (0.0, 0.15) if "Equity" in a else ((0.40, 0.85) if "Bond" in a else (0.0, 0.25))
            for a in assets
        )
        objective = lambda w: portfolio_stats(w, expected_returns, cov_matrix, rf)[1]
    elif horizon_years <= 7:
        # Medium-term: balanced hybrid
        bounds = tuple(
            (0.05, 0.40) if "Equity" in a else ((0.15, 0.50) if "Bond" in a else (0.0, 0.25))
            for a in assets
        )
        objective = lambda w: -portfolio_stats(w, expected_returns, cov_matrix, rf)[2]
    else:
        # Long-term: growth-oriented (max Sharpe with diversification caps)
        bounds = tuple(
            (0.05, 0.50) if "Equity" in a else ((0.05, 0.30) if "Bond" in a else (0.0, 0.25))
            for a in assets
        )
        objective = lambda w: -portfolio_stats(w, expected_returns, cov_matrix, rf)[2]

    constraints = ({"type": "eq", "fun": lambda w: np.sum(w) - 1.0},)
    res = minimize(objective, init_w, method="SLSQP", bounds=bounds, constraints=constraints)
    weights = pd.Series(res.x, index=assets)
    ret, vol, sharpe = portfolio_stats(res.x, expected_returns, cov_matrix, rf)
    return weights, ret, vol, sharpe