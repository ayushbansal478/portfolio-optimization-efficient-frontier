"""Interactive Plotly charts for the Streamlit UI."""

import numpy as np
import pandas as pd
import plotly.graph_objects as go


def plot_allocation_donut(values_dict: dict, title: str):
    fig = go.Figure(
        data=[go.Pie(labels=list(values_dict.keys()), values=list(values_dict.values()), hole=0.45, textinfo="label+percent")]
    )
    fig.update_layout(title=title, margin=dict(t=40, b=20, l=20, r=20), height=360)
    return fig


def plot_risk_contribution(rc_pct: pd.Series):
    fig = go.Figure(data=[go.Bar(x=rc_pct.index, y=rc_pct.values, marker_color="#EB6841")])
    fig.update_layout(
        title="Where Your Current Portfolio Risk Actually Comes From (%)",
        yaxis_title="Share of Total Risk (%)",
        height=360,
    )
    return fig


def plot_target_vs_current(rebal_df: pd.DataFrame):
    fig = go.Figure()
    fig.add_trace(go.Bar(name="Current %", x=rebal_df.index, y=rebal_df["Current %"]))
    fig.add_trace(go.Bar(name="Target %", x=rebal_df.index, y=rebal_df["Target %"]))
    fig.update_layout(
        barmode="group",
        title="Current vs. Restructured Target Allocation (%)",
        yaxis_title="Weight (%)",
        height=400,
    )
    return fig


def plot_monte_carlo_fan(paths: np.ndarray, target_fv: float, goal_name: str):
    months = np.arange(paths.shape[1])
    years = months / 12.0
    p10 = np.percentile(paths, 10, axis=0)
    p50 = np.percentile(paths, 50, axis=0)
    p90 = np.percentile(paths, 90, axis=0)

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=years, y=p90, mode="lines", line=dict(width=0), showlegend=False))
    fig.add_trace(
        go.Scatter(
            x=years,
            y=p10,
            mode="lines",
            fill="tonexty",
            fillcolor="rgba(0, 160, 176, 0.2)",
            line=dict(width=0),
            name="10th–90th Percentile",
        )
    )
    fig.add_trace(go.Scatter(x=years, y=p50, mode="lines", line=dict(color="#00A0B0", width=2.5), name="Median Path"))
    fig.add_hline(y=target_fv, line_dash="dash", line_color="#EB6841", annotation_text=f"Target: ₹{target_fv:,.0f}")
    fig.update_layout(
        title=f"Projected Wealth Paths — {goal_name}",
        xaxis_title="Years",
        yaxis_title="Portfolio Value (₹)",
        height=380,
    )
    return fig
