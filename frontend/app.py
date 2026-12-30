"""Landing page — hero, feature cards, and navigation into app/admin."""

import os
import sys
import streamlit as st

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from frontend.auth import current_user, logout
from frontend.theme import feature_card, hero, inject_theme

st.set_page_config(page_title="Portfolio Advisor", layout="centered")

inject_theme()

user = current_user()

hero(
    ["Diagnose your portfolio.", "Restructure with intent.", "Retire on plan."],
    "Paste your holdings in plain English, define real life goals, and get a data-driven "
    "rebalancing plan with Monte Carlo confidence — all in one place.",
)

c1, c2, c3 = st.columns(3)
with c1:
    feature_card(
        "🩺", "Portfolio Diagnosis",
        "See your blended return, volatility, Sharpe ratio and which asset actually "
        "drives your risk — not just what you own.",
    )
with c2:
    feature_card(
        "🎯", "Goal-Based Planning",
        "House, education, retirement — each goal gets its own horizon, inflation-adjusted "
        "target value and a required monthly SIP.",
    )
with c3:
    feature_card(
        "🧮", "Optimized Restructuring",
        "Efficient-frontier weights per goal, gap-first SIP routing and Monte Carlo "
        "success probabilities for every plan.",
    )

st.markdown("<br>", unsafe_allow_html=True)
_, center, _ = st.columns([1, 2, 1])
with center:
    if user is None:
        st.markdown(
            "<p class='hero-sub' style='text-align:center'>Sign in inside the app to save your session.</p>",
            unsafe_allow_html=True,
        )
    else:
        role_label = "Admin" if user.get("role") == "admin" else "Customer"
        st.markdown(
            f"<p class='hero-sub' style='text-align:center'>Signed in as "
            f"<b style='color:#0F172A'>{user['name']}</b> ({role_label})</p>",
            unsafe_allow_html=True,
        )
    st.markdown("<br>", unsafe_allow_html=True)
    if st.button("🚀  Launch the App", use_container_width=True, type="primary"):
        st.switch_page("pages/portfolio.py")
    st.markdown("<br>", unsafe_allow_html=True)
    if st.button("⚙️  Admin Dashboard", use_container_width=True):
        st.switch_page("pages/admin.py")
    st.markdown("<br>", unsafe_allow_html=True)
    if user is not None and st.button("🚪  Logout", use_container_width=True):
        logout()
        st.rerun()
