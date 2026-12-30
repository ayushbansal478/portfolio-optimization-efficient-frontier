"""Streamlit web app for Portfolio Diagnosis, Restructuring & Goal-Based Advisory."""

import datetime
import os
import sys
import pandas as pd
import streamlit as st

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from backend.data_ingestion import ASSET_CLASSES, fetch_live_market_data, get_default_cmas
from backend.goal_engine import future_value_goal, monte_carlo_success, required_monthly_sip
from backend.llm_advisor import generate_investment_narrative, is_ai_enabled, parse_user_input_to_structured
from backend.portfolio_math import (
    aggregate_holdings_by_category,
    diagnose_current_portfolio,
    optimize_for_horizon,
    portfolio_stats,
)
from backend.rebalancer import compute_rebalance_plan
from frontend.auth import logout, render_auth_gate
from frontend.charts import (
    plot_allocation_donut,
    plot_monte_carlo_fan,
    plot_risk_contribution,
    plot_target_vs_current,
)
from frontend.theme import inject_theme, page_banner, section_header

st.set_page_config(page_title="Portfolio Diagnosis & Restructuring Advisor", layout="wide")

inject_theme()

# Top navigation banner
page_banner(
    "Portfolio Diagnosis & Restructuring Platform",
    "Enter your holdings, map your goals, and get an optimized restructuring plan in minutes.",
)
title_col, home_col, admin_col, logout_col = st.columns([7, 1, 1, 1])
with home_col:
    if st.button("🏠 Home", use_container_width=True):
        st.switch_page("app.py")
with admin_col:
    if st.button("⚙️ Admin", use_container_width=True):
        st.switch_page("pages/admin.py")
with logout_col:
    if st.button("🚪 Logout", use_container_width=True):
        logout()
        st.switch_page("app.py")

# Login/signup gate — everything below this point requires a signed-in user.
user = render_auth_gate("customer")
st.caption(f"Signed in as **{user['name']}** ({user['email']})")

with st.sidebar:
    section_header("🎚️", "Investor Profile", "Risk appetite and market data source")
    risk_options = ["Conservative", "Moderate", "Aggressive"]
    risk_default = st.session_state.get("ai_risk_profile", "Moderate")
    risk_profile = st.selectbox(
        "What type of investor are you?",
        options=risk_options,
        index=risk_options.index(risk_default) if risk_default in risk_options else 1,
        help="Controls maximum equity exposure alongside your goal timelines.",
    )
    # Risk-free rate is set to India's 10Y G-Sec yield — not a user-facing knob.
    rf_rate = 0.065
    use_live = st.toggle("Fetch 10Y Live Data (yfinance)", value=False)

    if use_live:
        expected_returns, cov_matrix, data_source = fetch_live_market_data(years=10)
    else:
        expected_returns, cov_matrix, data_source = get_default_cmas()
    st.info(f"**Active Source:**\n{data_source}")

current_year = datetime.date.today().year

# ---------------------------------------------------------------------------
# Optional AI intake panel (renders above Tab 1). All LLM work happens inside
# backend/llm_advisor.py; this block only moves structured results into
# session state so the Tab 1 / Tab 2 editors and the sidebar pick them up.
# ---------------------------------------------------------------------------
pending_parse = st.session_state.pop("ai_parse_result", None)
if pending_parse is not None:
    if pending_parse.get("holdings"):
        st.session_state["holdings_base_df"] = pd.DataFrame(
            pending_parse["holdings"], columns=["Asset Name", "Category", "Current Value (₹)"]
        )
    if pending_parse.get("goals"):
        st.session_state["goals_base_df"] = pd.DataFrame(
            pending_parse["goals"],
            columns=["Goal", "Today's Cost (₹)", "Target Year", "Inflation (%)"],
        )
    if pending_parse.get("risk_profile"):
        st.session_state["ai_risk_profile"] = pending_parse["risk_profile"]
    for widget_key in ("holdings_editor", "goals_editor"):
        st.session_state.pop(widget_key, None)
    st.session_state["ai_fill_notice"] = (
        ("warning", pending_parse["notice"])
        if pending_parse.get("notice")
        else ("success", "AI auto-fill applied — review the tabs below and adjust anything before running the numbers.")
    )
    st.rerun()

fill_notice = st.session_state.pop("ai_fill_notice", None)
if fill_notice is not None:
    kind, message = fill_notice
    (st.warning if kind == "warning" else st.success)(message)

with st.container(border=True):
    section_header(
        "🤖", "Describe Your Portfolio & Goals in Plain English",
        "Optional — let AI auto-fill the editors below, or skip straight to the tabs.",
    )
    ai_hint = (
        "Powered by Gemini — categories are mapped strictly to the modeled asset classes."
        if is_ai_enabled()
        else "AI features need a GEMINI_API_KEY (environment variable, .env, or Streamlit secrets); "
        "the deterministic engine works without it."
    )
    st.caption(ai_hint)
    ai_user_text = st.text_area(
        "Describe Your Portfolio & Goals in Plain English",
        height=150,
        label_visibility="collapsed",
        placeholder=(
            "e.g. I'm 34, moderately risk-taking, and want to retire aggressively. I hold HDFC Bank "
            "stocks worth 8 lakh, a Parag Parikh flexi-cap fund of 6 lakh, an S&P 500 ETF of 3 lakh, "
            "SGBs of 2 lakh, PPF of 12 lakh and an FD of 5 lakh. Goals: a house down payment of 40 lakh "
            "in 4 years, my kid's college at 60 lakh in 12 years, and retirement at 3 crore in 26 years."
        ),
    )
    if st.button("Auto-Fill with AI", type="primary", disabled=not ai_user_text.strip()):
        with st.spinner("Reading your description with Gemini..."):
            parsed_result = parse_user_input_to_structured(
                ai_user_text, ASSET_CLASSES, user_id=user.get("id")
            )
        st.session_state["ai_parse_result"] = parsed_result
        st.rerun()



tab1, tab2, tab3 = st.tabs(
    ["🩺  1 · My Portfolio & Diagnosis", "🎯  2 · My Goals", "🧭  3 · Restructuring Plan"]
)

# Tab 1: Intake + Diagnosis
with tab1:
    section_header("📥", "Enter Your Current Holdings", "Type directly, upload a file, or auto-fill with AI above.")

    # --- Excel / CSV upload ---
    with st.expander("📂 Upload Holdings from Excel / CSV", expanded=False):
        st.markdown(
            "Upload a file with these **three columns** (column names must match exactly):\n\n"
            "| Asset Name | Category | Current Value (₹) |\n"
            "|---|---|---|\n"
            "| HDFC Bank | Indian Equity (Nifty 50) | 350000 |\n\n"
            f"**Valid categories:** {', '.join(f'`{c}`' for c in ASSET_CLASSES)}"
        )

        # Downloadable template
        template_df = pd.DataFrame(
            [
                {"Asset Name": "HDFC Bank (Direct Stock)", "Category": "Indian Equity (Nifty 50)", "Current Value (₹)": 350000},
                {"Asset Name": "S&P 500 Index ETF", "Category": "US Equity (S&P 500)", "Current Value (₹)": 300000},
                {"Asset Name": "Sovereign Gold Bond", "Category": "Gold", "Current Value (₹)": 200000},
                {"Asset Name": "Public Provident Fund", "Category": "Bonds / Debt", "Current Value (₹)": 450000},
                {"Asset Name": "Embassy REIT", "Category": "Real Estate (REITs)", "Current Value (₹)": 150000},
            ]
        )
        st.download_button(
            label="⬇️ Download Template (.csv)",
            data=template_df.to_csv(index=False).encode("utf-8"),
            file_name="holdings_template.csv",
            mime="text/csv",
        )

        uploaded_file = st.file_uploader(
            "Upload your holdings file",
            type=["xlsx", "xls", "csv"],
            label_visibility="collapsed",
        )
        if uploaded_file is not None:
            try:
                if uploaded_file.name.endswith(".csv"):
                    uploaded_df = pd.read_csv(uploaded_file)
                else:
                    uploaded_df = pd.read_excel(uploaded_file)

                required_cols = {"Asset Name", "Category", "Current Value (₹)"}
                missing_cols = required_cols - set(uploaded_df.columns)
                if missing_cols:
                    st.error(f"Missing column(s): {', '.join(missing_cols)}. Download the template above for the correct format.")
                else:
                    uploaded_df = uploaded_df[list(required_cols)].copy()
                    bad_categories = uploaded_df[~uploaded_df["Category"].isin(ASSET_CLASSES)]["Category"].unique().tolist()
                    if bad_categories:
                        st.error(
                            f"Unrecognised category value(s): {', '.join(bad_categories)}.\n\n"
                            f"Must be one of: {', '.join(ASSET_CLASSES)}"
                        )
                    else:
                        st.session_state["holdings_base_df"] = uploaded_df.reset_index(drop=True)
                        for widget_key in ("holdings_editor",):
                            st.session_state.pop(widget_key, None)
                        st.success(f"Loaded {len(uploaded_df)} holding(s) from **{uploaded_file.name}**.")
                        st.rerun()
            except Exception as e:
                st.error(f"Could not read the file: {e}")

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

    holdings_base_df = st.session_state.get("holdings_base_df", sample_holdings)
    holdings_df = st.data_editor(
        holdings_base_df,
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
    section_header("❤️‍🩹", "Your Current Portfolio Health", "One blended view across everything you own.")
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
            st.info(
                f"**Key Insight:** **{diag['top_risk_asset']}** drives **{top_pct:.1f}%** of your total portfolio risk — "
                "the restructuring plan in Tab 3 targets exactly this concentration."
            )

# Tab 2: Financial Goals
with tab2:
    section_header("🎯", "Define Your Future Financial Goals", "Each goal gets its own horizon, inflation and SIP requirement.")

    # --- Goals upload ---
    with st.expander("📂 Upload Goals from Excel / CSV", expanded=False):
        st.markdown(
            "Upload a file with these **four columns** (column names must match exactly):\n\n"
            "| Goal | Today's Cost (₹) | Target Year | Inflation (%) |\n"
            "|---|---|---|---|\n"
            "| Retirement | 15000000 | 2050 | 6.0 |\n"
        )
        goals_template_df = pd.DataFrame(
            [
                {"Goal": "House Down Payment", "Today's Cost (₹)": 1500000, "Target Year": current_year + 4, "Inflation (%)": 6.0},
                {"Goal": "Children's Education", "Today's Cost (₹)": 2500000, "Target Year": current_year + 12, "Inflation (%)": 8.0},
                {"Goal": "Retirement", "Today's Cost (₹)": 15000000, "Target Year": current_year + 25, "Inflation (%)": 6.0},
            ]
        )
        st.download_button(
            label="⬇️ Download Template (.csv)",
            data=goals_template_df.to_csv(index=False).encode("utf-8"),
            file_name="goals_template.csv",
            mime="text/csv",
        )
        uploaded_goals = st.file_uploader(
            "Upload your goals file",
            type=["xlsx", "xls", "csv"],
            label_visibility="collapsed",
            key="goals_uploader",
        )
        if uploaded_goals is not None:
            try:
                if uploaded_goals.name.endswith(".csv"):
                    uploaded_goals_df = pd.read_csv(uploaded_goals)
                else:
                    uploaded_goals_df = pd.read_excel(uploaded_goals)

                required_goal_cols = {"Goal", "Today's Cost (₹)", "Target Year", "Inflation (%)"}
                missing_goal_cols = required_goal_cols - set(uploaded_goals_df.columns)
                if missing_goal_cols:
                    st.error(f"Missing column(s): {', '.join(missing_goal_cols)}. Download the template above for the correct format.")
                else:
                    uploaded_goals_df = uploaded_goals_df[list(required_goal_cols)].copy()
                    st.session_state["goals_base_df"] = uploaded_goals_df.reset_index(drop=True)
                    st.session_state.pop("goals_editor", None)
                    st.success(f"Loaded {len(uploaded_goals_df)} goal(s) from **{uploaded_goals.name}**.")
                    st.rerun()
            except Exception as e:
                st.error(f"Could not read the file: {e}")

    default_goals = pd.DataFrame(
        [
            {"Goal": "House Down Payment", "Today's Cost (₹)": 1500000, "Target Year": current_year + 4, "Inflation (%)": 6.0},
            {"Goal": "Children's Education", "Today's Cost (₹)": 2500000, "Target Year": current_year + 12, "Inflation (%)": 8.0},
            {"Goal": "Retirement", "Today's Cost (₹)": 15000000, "Target Year": current_year + 25, "Inflation (%)": 6.0},
        ]
    )
    goals_base_df = st.session_state.get("goals_base_df", default_goals)
    goals_df = st.data_editor(
        goals_base_df,
        num_rows="dynamic",
        use_container_width=True,
        key="goals_editor",
    )

# Tab 3: Restructuring Plan
with tab3:
    section_header(
        "🧭", f"Your Restructuring Plan — {risk_profile} Investor",
        "Optimized allocation per goal, blended into one actionable plan.",
    )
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
        with st.container(border=True):
            section_header("⚡", "Current vs. Restructured Portfolio", "What the optimized blend changes, at a glance.")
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
        section_header("🗓️", "Goal-by-Goal Plan & Required SIPs", "The monthly investment each goal actually needs.")
        summary_df = pd.DataFrame(goal_results)[
            ["Goal", "Years", "Future Value (₹)", "Exp. Return (%)", "Exp. Risk (%)", "Required SIP (₹/mo)"]
        ]
        st.dataframe(summary_df, use_container_width=True, hide_index=True)
        st.metric("Total Recommended Monthly SIP", f"₹{total_sip:,.0f} / month")

        rebal_df = compute_rebalance_plan(holdings, blended_weights, total_sip)
        section_header("🧮", "Where to Invest Your New Monthly SIP", "Gap-first rebalancing — money flows to underweight classes first.")
        st.dataframe(rebal_df, use_container_width=True, hide_index=True)
        st.plotly_chart(plot_target_vs_current(rebal_df), use_container_width=True)

        section_header("🎲", "Monte Carlo Goal Success Simulation", "Thousands of simulated market paths stress-test each goal.")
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

        # AI Advisory Summary: explains the exact engine outputs computed above.
        st.divider()
        section_header("✨", "AI Advisory Summary", "A plain-English explanation of the numbers computed above.")
        if not is_ai_enabled():
            st.caption(
                "No GEMINI_API_KEY found — clicking below returns a rules-based summary of the same "
                "computed numbers. Set the key (env var, .env, or Streamlit secrets) for the "
                "Gemini-written personalized explanation."
            )
        if st.button("Generate Personalized Explanation", type="primary"):
            goals_summary = [
                {
                    "Goal": g["Goal"],
                    "Years": g["Years"],
                    "Future Value (₹)": g["Future Value (₹)"],
                    "Exp. Return (%)": g["Exp. Return (%)"],
                    "Exp. Risk (%)": g["Exp. Risk (%)"],
                    "Required SIP (₹/mo)": g["Required SIP (₹/mo)"],
                }
                for g in goal_results
            ]
            with st.spinner("Gemini is turning your numbers into a plain-English plan..."):
                st.session_state["ai_narrative"] = generate_investment_narrative(
                    diag, goals_summary, rebal_df, risk_profile, user_id=user.get("id")
                )
        if "ai_narrative" in st.session_state:
            st.markdown(st.session_state["ai_narrative"], unsafe_allow_html=False)
