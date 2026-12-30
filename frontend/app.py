"""Landing page — choose between the customer app and the admin dashboard."""

import os
import sys
import streamlit as st

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

st.set_page_config(page_title="Portfolio Advisor", layout="centered")

# Hide sidebar nav
st.markdown(
    "<style>[data-testid='stSidebarNav'] { display: none; }</style>",
    unsafe_allow_html=True,
)

_, center, _ = st.columns([1, 2, 1])
with center:
    st.markdown("<br><br>", unsafe_allow_html=True)
    st.markdown("## 📊 Portfolio Diagnosis & Restructuring Platform")
    st.markdown("Where would you like to go?")
    st.markdown("<br>", unsafe_allow_html=True)

    if st.button("🚀  Open App", use_container_width=True, type="primary"):
        st.switch_page("pages/portfolio.py")

    st.markdown("<br>", unsafe_allow_html=True)

    if st.button("⚙️  Admin Dashboard", use_container_width=True):
        st.switch_page("pages/admin.py")
