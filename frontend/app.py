"""Streamlit web app for Portfolio Diagnosis, Restructuring & Goal-Based Advisory."""

import datetime
import os
import sys
import pandas as pd
import streamlit as st

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from backend.data_ingestion import ASSET_CLASSES, fetch_live_market_data, get_default_cmas
from backend.goal_engine import future_value_goal, monte_carlo_success, required_monthly_sip
from backend.portfolio_math import (
    aggregate_holdings_by_category,
    diagnose_current_portfolio,
    optimize_for_horizon,
    portfolio_stats,
)
from backend.rebalancer import compute_rebalance_plan
from frontend.charts import (
    plot_allocation_donut,
    plot_monte_carlo_fan,
    plot_risk_contribution,
    plot_target_vs_current,
)

st.set_page_config(page_title="Portfolio Diagnosis & Restructuring Advisor", layout="wide")
st.title("Portfolio Diagnosis & Restructuring Platform")

with st.sidebar:
    st.header("Investor Profile & Data")
    risk_profile = st.selectbox(
        "What type of investor are you?",
        options=["Conservative", "Moderate", "Aggressive"],
        index=1,
        help="Controls maximum equity exposure alongside your goal timelines.",
    )
    rf_rate = st.slider("Risk-Free Rate (%)", min_value=2.0, max_value=8.0, value=5.0, step=0.25) / 100.0
    use_live = st.toggle("Fetch 10Y Live Data (yfinance)", value=False)

    if use_live:
        expected_returns, cov_matrix, data_source = fetch_live_market_data(years=10)
    else:
        expected_returns, cov_matrix, data_source = get_default_cmas()
    st.info(f"**Active Source:**\n{data_source}")

current_year = datetime.date.today().year

tab1, tab2, tab3 = st.tabs(["1. My Portfolio & Diagnosis", "2. My Goals", "3. Restructuring Plan"])

# Tab 1: Intake + Diagnosis
with tab1:
    st.subheader("Enter Your Current Holdings (₹)")
    sample_holdings = pd.DataFrame(
        [
            {"Asset Name": "HDFC Bank (Direct Stock)", "Category": ASSET_CLASSES[0], "Current Value (₹)": 350000},
            {"Asset Name": "Reliance Industries (Direct Stock)", "Category": ASSET_CLASSES[0], "Current Value (₹)": 250000},
            {"Asset Name": "Parag Parikh Flexi Cap Fund (MF)", "Category": ASSET_CLASSES[0], "Current Value (₹)": 400000},
            {"Asset Name": "S&P 500 Index ETF (N100)", "Category": ASSET_CLASSES[1], "Current Value (₹)": 300000},
            {"Asset Name": "Sovereign Gold Bond (SGB)", "Category": ASSET_CLASSES[2], "Current Value (₹)": 200000},
            {"Asset Name": "Public Provident Fund (PPF)", "Category": ASSET_CLASSES[3], "Current Value (₹)": 450000},
            {"Asset Name": "Bank Fixed Deposit (5Y)", "Category": ASSET_CLASSES[3], "Current Value (₹)": 300000},
            {"Asset Name": "Embassy REIT (Direct)", "Category": ASSET_CLASSES[4], "Current Value (₹)": 150000},
        ],
        columns=["Asset Name", "Category", "Current Value (₹)"],
    )

    holdings_df = st.data_editor(
        sample_holdings,
        num_rows="dynamic",
        use_container_width=True,
        column_config={
            "Asset Name": st.column_config.TextColumn(
                "Asset Name",
                help="Any stock, mutual fund, SGB, FD, PPF, ETF, etc. you currently hold.",
            ),
            "Category": st.column_config.SelectboxColumn(
                "Category",
                options=ASSET_CLASSES,
                required=True,
                help="Map this holding to one of the modeled asset classes.",
            ),
            "Current Value (₹)": st.column_config.NumberColumn(
                "Current Value (₹)",
                min_value=0,
                step=1000,
                format="₹%d",
                help="Current market value of this holding in rupees.",
            ),
        },
        key="holdings_editor",
    )

    holdings = aggregate_holdings_by_category(holdings_df, ASSET_CLASSES)
    st.caption(
        f"Aggregated across {len(holdings_df)} holding row(s): **₹{sum(holdings.values()):,.0f}** total."
    )

    diag = diagnose_current_portfolio(holdings, expected_returns, cov_matrix, rf=rf_rate)

    st.divider()
    st.subheader("Your Current Portfolio Health (Single Blended View)")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Invested", f"₹{diag['total_value']:,.0f}")
    m2.metric("Blended Expected Return", f"{diag['expected_return'] * 100:.2f}%")
    m3.metric("Annual Volatility (Risk)", f"{diag['volatility'] * 100:.2f}%")
    m4.metric("Sharpe Ratio", f"{diag['sharpe']:.2f}")

    if diag["total_value"] > 0:
        c1, c2 = st.columns(2)
        with c1:
            st.plotly_chart(plot_allocation_donut(holdings, "Current Portfolio Breakdown"), use_container_width=True)
        with c2:
            st.plotly_chart(plot_risk_contribution(diag["risk_contribution_pct"]), use_container_width=True)
        if diag["top_risk_asset"]:
            top_pct = diag["risk_contribution_pct"][diag["top_risk_asset"]]
            st.caption(f"**Key Insight:** **{diag['top_risk_asset']}** drives **{top_pct:.1f}%** of your total portfolio risk.")

# Tab 2: Financial Goals
with tab2:
    st.subheader("Define Your Future Financial Goals")
    default_goals = pd.DataFrame(
        [
            {"Goal": "House Down Payment", "Today's Cost (₹)": 1500000, "Target Year": current_year + 4, "Inflation (%)": 6.0},
            {"Goal": "Children's Education", "Today's Cost (₹)": 2500000, "Target Year": current_year + 12, "Inflation (%)": 8.0},
            {"Goal": "Retirement", "Today's Cost (₹)": 15000000, "Target Year": current_year + 25, "Inflation (%)": 6.0},
        ]
    )
    goals_df = st.data_editor(default_goals, num_rows="dynamic", use_container_width=True)

# Tab 3: Restructuring Plan
with tab3:
    st.subheader(f"Restructuring Plan ({risk_profile} Investor)")
    if goals_df.empty:
        st.warning("Add at least one goal in Tab 2.")
    else:
        goal_results = []
        total_sip = 0.0
        blended_weights = pd.Series(0.0, index=ASSET_CLASSES)

        for _, row in goals_df.iterrows():
            name = str(row["Goal"])
            cost = float(row["Today's Cost (₹)"])
            years = max(1, int(row["Target Year"]) - current_year)
            infl = float(row["Inflation (%)"]) / 100.0

            fv = future_value_goal(cost, infl, years)
            w, exp_r, exp_v, _ = optimize_for_horizon(
                expected_returns, cov_matrix, years, risk_profile=risk_profile, rf=rf_rate
            )
            sip = required_monthly_sip(fv, exp_r, years)

            total_sip += sip
            blended_weights += w * sip
            goal_results.append(
                {
                    "Goal": name,
                    "Years": years,
                    "Future Value (₹)": round(fv, 0),
                    "Exp. Return (%)": round(exp_r * 100, 2),
                    "Exp. Risk (%)": round(exp_v * 100, 2),
                    "Required SIP (₹/mo)": round(sip, 0),
                    "weights": w,
                    "ret": exp_r,
                    "vol": exp_v,
                }
            )

        blended_weights = blended_weights / blended_weights.sum() if blended_weights.sum() > 0 else blended_weights
        new_ret, new_vol, new_sharpe = portfolio_stats(blended_weights.values, expected_returns, cov_matrix, rf=rf_rate)

        # Current vs. Restructured Comparison Card
        st.markdown("#### Current vs. Restructured Portfolio")
        k1, k2, k3 = st.columns(3)
        k1.metric(
            "Expected Return",
            f"{new_ret * 100:.2f}%",
            delta=f"{(new_ret - diag['expected_return']) * 100:+.2f}% vs current",
        )
        k2.metric(
            "Volatility (Risk)",
            f"{new_vol * 100:.2f}%",
            delta=f"{(new_vol - diag['volatility']) * 100:+.2f}% vs current",
            delta_color="inverse",
        )
        k3.metric(
            "Sharpe Ratio",
            f"{new_sharpe:.2f}",
            delta=f"{new_sharpe - diag['sharpe']:+.2f} vs current",
        )

        st.divider()
        summary_df = pd.DataFrame(goal_results)[
            ["Goal", "Years", "Future Value (₹)", "Exp. Return (%)", "Exp. Risk (%)", "Required SIP (₹/mo)"]
        ]
        st.dataframe(summary_df, use_container_width=True)
        st.metric("Total Recommended Monthly SIP", f"₹{total_sip:,.0f} / month")

        rebal_df = compute_rebalance_plan(holdings, blended_weights, total_sip)
        st.subheader("Where to Invest Your New Monthly SIP (Gap-First Rebalancing)")
        st.dataframe(rebal_df, use_container_width=True)
        st.plotly_chart(plot_target_vs_current(rebal_df), use_container_width=True)

        st.subheader("Monte Carlo Goal Success Simulation")
        selected_name = st.selectbox("Select Goal to Simulate", [g["Goal"] for g in goal_results])
        chosen = next(g for g in goal_results if g["Goal"] == selected_name)
        paths, prob = monte_carlo_success(
            target_fv=chosen["Future Value (₹)"],
            monthly_sip=chosen["Required SIP (₹/mo)"],
            initial_lumpsum=0.0,
            annual_return=chosen["ret"],
            annual_vol=chosen["vol"],
            years=chosen["Years"],
        )
        st.metric(f"Estimated Success Probability ({selected_name})", f"{prob * 100:.1f}%")
        st.plotly_chart(plot_monte_carlo_fan(paths, chosen["Future Value (₹)"], selected_name), use_container_width=True)
