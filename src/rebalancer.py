"""Compare current portfolio vs. blended target weights and route new monthly SIP money."""

import pandas as pd


def compute_rebalance_plan(current_holdings: dict, target_weights: pd.Series, monthly_sip: float) -> pd.DataFrame:
    """Compute current vs. target allocation and suggest where to route new monthly SIP cash first."""
    assets = list(target_weights.index)
    current_vals = pd.Series({a: float(current_holdings.get(a, 0.0)) for a in assets})
    total_current = current_vals.sum()
    current_pct = current_vals / total_current if total_current > 0 else pd.Series(0.0, index=assets)

    target_vals = target_weights * (total_current + monthly_sip)
    shortfall = (target_vals - current_vals).clip(lower=0.0)
    total_shortfall = shortfall.sum()

    if total_shortfall > 0:
        suggested_sip = (shortfall / total_shortfall) * monthly_sip
    else:
        suggested_sip = target_weights * monthly_sip

    df = pd.DataFrame(
        {
            "Current Value (₹)": current_vals.round(0),
            "Current %": (current_pct * 100).round(2),
            "Target %": (target_weights * 100).round(2),
            "Gap %": ((target_weights - current_pct) * 100).round(2),
            "Suggested Monthly SIP (₹)": suggested_sip.round(0),
        }
    )
    return df