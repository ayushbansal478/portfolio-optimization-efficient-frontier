"""Goal sizing, inflation adjustment, monthly SIP solver, and Monte Carlo success simulation."""

import numpy as np


def future_value_goal(present_cost: float, inflation_rate: float, years: int) -> float:
    """Adjust today's goal cost for inflation over `years`."""
    return present_cost * ((1.0 + inflation_rate) ** years)


def required_monthly_sip(target_fv: float, annual_return: float, years: int, initial_lumpsum: float = 0.0) -> float:
    """Compute required monthly SIP (₹) to reach target_fv after compounding any initial lumpsum."""
    months = max(1, int(years * 12))
    r_m = annual_return / 12.0
    fv_lump = initial_lumpsum * ((1.0 + r_m) ** months)
    gap = max(0.0, target_fv - fv_lump)
    if gap == 0.0:
        return 0.0
    if r_m == 0.0:
        return gap / months
    return gap * r_m / (((1.0 + r_m) ** months) - 1.0)


def monte_carlo_success(
    target_fv: float,
    monthly_sip: float,
    initial_lumpsum: float,
    annual_return: float,
    annual_vol: float,
    years: int,
    n_sims: int = 500,
    seed: int = 42,
):
    """Run Monte Carlo simulation of monthly portfolio paths and return probability of hitting target_fv."""
    rng = np.random.default_rng(seed)
    months = max(1, int(years * 12))
    mu_m = annual_return / 12.0
    sigma_m = annual_vol / np.sqrt(12.0)

    paths = np.zeros((n_sims, months + 1))
    paths[:, 0] = initial_lumpsum

    shocks = rng.normal(mu_m, sigma_m, size=(n_sims, months))
    for t in range(1, months + 1):
        paths[:, t] = np.maximum(0.0, paths[:, t - 1] * (1.0 + shocks[:, t - 1]) + monthly_sip)

    success_prob = float(np.mean(paths[:, -1] >= target_fv))
    return paths, success_prob