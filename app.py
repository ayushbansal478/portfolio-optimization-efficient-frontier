"""Streamlit web app for Goal-Based Portfolio Advisory."""

import datetime
import pandas as pd
import streamlit as st

from src.data_ingestion import ASSET_CLASSES, fetch_live_market_data, get_default_cmas
from src.goal_engine import future_value_goal, monte_carlo_success, required_monthly_sip
from src.portfolio_math import optimize_for_horizon
from src.rebalancer import compute_rebalance_plan
from src.visualization import plot_allocation_donut, plot_monte_carlo_fan, plot_target_vs_current

st.set_page_config(page_title="Goal-Based Portfolio Advisor", layout="wide")
st.title("Goal-Based Portfolio Advisory Platform")

# Sidebar: Data source toggle
with st.sidebar:
    st.header("Market Data Source")
    use_live = st.toggle("Fetch 10Y Live Data (yfinance)", value=False)
    rf_rate = st.slider("Risk-Free Rate (%)", min_value=2.0, max_value=8.0, value=5.0, step=0.25) / 100.0
    if use_live:
        expected_returns, cov_matrix, data_source = fetch_live_market_data(years=10)
    else:
        expected_returns, cov_matrix, data_source = get_default_cmas()
    st.info(f"**Active Source:**\n{data_source}")

current_year = datetime.date.today().year

tab1, tab2, tab3 = st.tabs(["1. My Portfolio", "2. My Goals", "3. Action Plan & Projections"])

# Tab 1: Current Portfolio
with tab1:
    st.subheader("Enter Your Current Holdings (₹)")
    holdings = {}
    cols = st.columns(len(ASSET_CLASSES))
    defaults = [300000, 150000, 100000, 200000, 50000]
    for col, asset, default_val in zip(cols, ASSET_CLASSES, defaults):
        with col:
            holdings[asset] = st.number_input(asset, min_value=0, value=default_val, step=10000)

    total_invested = sum(holdings.values())
    st.metric("Total Current Portfolio", f"₹{total_invested:,.0f}")
    if total_invested > 0:
        st.plotly_chart(plot_allocation_donut(holdings, "Current Portfolio Breakdown"), use_container_width=True)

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

# Tab 3: Action Plan & Projections
with tab3:
    st.subheader("Recommended Allocation & Monthly SIP Plan")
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
            w, exp_r, exp_v, _ = optimize_for_horizon(expected_returns, cov_matrix, years, rf=rf_rate)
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

        summary_df = pd.DataFrame(goal_results)[
            ["Goal", "Years", "Future Value (₹)", "Exp. Return (%)", "Exp. Risk (%)", "Required SIP (₹/mo)"]
        ]
        st.dataframe(summary_df, use_container_width=True)
        st.metric("Total Recommended Monthly SIP", f"₹{total_sip:,.0f} / month")

        blended_weights = blended_weights / blended_weights.sum() if blended_weights.sum() > 0 else blended_weights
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