"""Interactive Plotly charts for the Streamlit UI, styled with the shared theme."""

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from frontend.theme import NEGATIVE, chart_layout

_rupee_hover = ":,.0f"


def plot_allocation_donut(values_dict: dict, title: str):
    labels = list(values_dict.keys())
    values = list(values_dict.values())
    total = sum(values)
    palette = ["#5A67D8", "#3E9BD8", "#F2A93B", "#9F7AEA", "#00A77E", "#E17055", "#2AB7A9", "#5E6AD2"]

    fig = go.Figure(
        data=[
            go.Pie(
                labels=labels,
                values=values,
                hole=0.55,
                sort=False,
                marker=dict(
                    colors=[palette[i % len(palette)] for i in range(len(labels))],
                    line=dict(color="#FFFFFF", width=3),
                ),
                textinfo="percent",
                texttemplate="%{percent:.0%}",
                textfont=dict(size=13, color="#0F172A"),
                hovertemplate="<b>%{label}</b><br>₹%{value:,.0f} (%{percent})<extra></extra>",
            )
        ]
    )
    fig.update_layout(
        title=dict(text=title, x=0.5),
        annotations=[
            dict(
                text=f"<b>₹{total / 100000:,.1f}L</b><br><span style='font-size:11px;color:#5B6472'>Total</span>",
                showarrow=False,
                font=dict(size=19, color="#0F172A", family="Space Grotesk, Inter, sans-serif"),
            )
        ],
        showlegend=True,
        legend=dict(orientation="h", y=-0.12, font=dict(size=12)),
        height=380,
    )
    return chart_layout(fig)


def plot_risk_contribution(rc_pct: pd.Series):
    rc = rc_pct.sort_values(ascending=True)
    share_of_total = rc / rc.sum() if rc.sum() else rc
    # Deepen the accent colour proportionally to how dominant each asset's risk is.
    colors = [f"rgba(90,103,216,{0.35 + 0.65 * min(1.0, s)})" for s in share_of_total]
    colors = [
        NEGATIVE if (s == share_of_total.max() and share_of_total.max() > 0.5) else c
        for s, c in zip(share_of_total, colors)
    ]

    fig = go.Figure(
        data=[
            go.Bar(
                x=rc.values,
                y=rc.index,
                orientation="h",
                marker=dict(color=colors, line=dict(color="rgba(15,23,42,0.08)", width=1)),
                text=[f"{v:.1f}%" for v in rc.values],
                textposition="outside",
                textfont=dict(size=12, color="#0F172A"),
                hovertemplate="<b>%{y}</b> drives %{x:.1f}% of portfolio risk<extra></extra>",
            )
        ]
    )
    # Give enough left margin so the longest asset-class label is never clipped.
    max_label_len = max((len(str(lbl)) for lbl in rc.index), default=10)
    left_margin = max(120, min(max_label_len * 7, 240))
    fig.update_layout(
        title=dict(text="Where Your Risk Actually Comes From", x=0.5),
        xaxis_title="Share of total portfolio risk (%)",
        height=380,
        margin=dict(t=52, b=28, l=left_margin, r=40),
    )
    return chart_layout(fig)


def plot_target_vs_current(rebal_df: pd.DataFrame):
    cats = list(rebal_df.index)
    current = rebal_df["Current %"].values
    target = rebal_df["Target %"].values

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            name="Current",
            x=cats,
            y=current,
            marker=dict(color="#C7CBD8", line=dict(color="#B3B9CC", width=1)),
            text=[f"{v:.0f}%" for v in current],
            textposition="outside",
            textfont=dict(size=11, color="#5B6472"),
            hovertemplate="Current %{x}: %{y:.1f}%<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            name="Target",
            x=cats,
            y=target,
            marker=dict(color="#5A67D8", line=dict(color="#5A67D8", width=1)),
            text=[f"{v:.0f}%" for v in target],
            textposition="outside",
            textfont=dict(size=11, color="#5A67D8"),
            hovertemplate="Target %{x}: %{y:.1f}%<extra></extra>",
        )
    )
    fig.update_layout(
        barmode="group",
        bargap=0.28,
        bargroupgap=0.06,
        title=dict(text="Current vs. Restructured Allocation", x=0.5),
        yaxis_title="Weight (%)",
        yaxis=dict(ticksuffix="%"),
        legend=dict(orientation="h", y=1.12, x=0.5, xanchor="center"),
        height=420,
    )
    return chart_layout(fig)


def plot_monte_carlo_fan(paths: np.ndarray, target_fv: float, goal_name: str):
    months = np.arange(paths.shape[1])
    years = months / 12.0
    p10 = np.percentile(paths, 10, axis=0)
    p50 = np.percentile(paths, 50, axis=0)
    p90 = np.percentile(paths, 90, axis=0)
    final = paths[:, -1]

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=np.concatenate([years, years[::-1]]),
            y=np.concatenate([p90, p10[::-1]]),
            fill="toself",
            fillcolor="rgba(90,103,216,0.16)",
            line=dict(width=0),
            hoverinfo="skip",
            name="10th–90th percentile band",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=years,
            y=p50,
            mode="lines",
            line=dict(color="#5A67D8", width=3, shape="spline"),
            name="Median path",
            hovertemplate="Year %{x:.1f}<br>₹%{y:,.0f}<extra>Median</extra>",
        )
    )
    fig.add_hline(
        y=target_fv,
        line_dash="dash",
        line_color="#00A77E",
        line_width=2,
        annotation_text=f"Target: ₹{target_fv / 100000:,.0f}L",
        annotation_position="top left",
        annotation_font=dict(color="#00A77E", size=12),
    )
    fig.update_layout(
        title=dict(text=f"Projected Wealth Paths — {goal_name}", x=0.5),
        xaxis_title="Years from today",
        yaxis_title="Portfolio value (₹)",
        yaxis_tickformat="~s",
        hovermode="x unified",
        height=420,
        legend=dict(orientation="h", y=1.14, x=0.5, xanchor="center"),
    )
    return chart_layout(fig)
