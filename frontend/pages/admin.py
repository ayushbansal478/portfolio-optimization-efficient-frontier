"""Admin dashboard — registered users, AI call logs, market data, and system diagnostics.

Access: /admin in the Streamlit multipage sidebar. Protected by the shared
sign-up/sign-in gate (accounts live in data/users.db); only the admin role
gets in. The admin account is seeded from ADMIN_USERNAME / ADMIN_PASSWORD
(.env, env vars, or Streamlit secrets) and falls back to admin / admin123.
"""

from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

# Load .env so ADMIN_PASSWORD and GEMINI vars are available without manual export.
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(ROOT_DIR, ".env"))
except ImportError:
    pass

from backend.ai_call_log import LOG_PATH, read_ai_calls, summarize_ai_calls
from backend.auth import DB_PATH, admin_password_is_default, list_users
from frontend.auth import logout, render_auth_gate
from backend.data_ingestion import ASSET_CLASSES, get_default_cmas, _load_fresh_cache
from frontend.theme import chart_layout, inject_theme, page_banner, section_header

st.set_page_config(page_title="Admin — Backend Dashboard", layout="wide")

inject_theme()

# ---------------------------------------------------------------------------
# Auth gate — sign-up/sign-in forms for anonymous visitors; only the admin
# role gets past this point. The admin account is seeded into the users DB
# from ADMIN_USERNAME / ADMIN_PASSWORD (defaults: admin / admin123).
# ---------------------------------------------------------------------------
user = render_auth_gate("admin")

# ---------------------------------------------------------------------------
# Dashboard (only reached after successful admin auth)
# ---------------------------------------------------------------------------
if admin_password_is_default():
    st.warning(
        "The admin account is using the built-in fallback password (`admin123`). "
        "Set `ADMIN_PASSWORD` in `.env` to rotate it."
    )

col_title, col_back, col_logout = st.columns([6, 1, 1])
with col_title:
    page_banner("⚙️ Admin — Backend Dashboard", "Users, AI call telemetry, market assumptions and system health.")
if col_back.button("← Home", use_container_width=True):
    st.switch_page("app.py")
if col_logout.button("Logout", use_container_width=True):
    logout()
    st.switch_page("app.py")

tab_users, tab_logs, tab_market, tab_system = st.tabs(
    ["👥 Registered Users", "📋 AI Call Logs", "📈 Market Data", "🖥️ System Info"]
)

# ---------------------------------------------------------------------------
# Tab 0: Registered Users
# ---------------------------------------------------------------------------
with tab_users:
    users = list_users()
    customers = [u for u in users if u["role"] == "customer"]
    admins = [u for u in users if u["role"] == "admin"]

    u1, u2, u3 = st.columns(3)
    u1.metric("Total Accounts", len(users))
    u2.metric("Customers", len(customers))
    u3.metric("Admins", len(admins))

    if users:
        users_df = pd.DataFrame(users)[["id", "name", "email", "phone", "role", "created_at"]]
        users_df = users_df.rename(
            columns={
                "id": "ID",
                "name": "Name",
                "email": "Email ID",
                "phone": "Phone",
                "role": "Role",
                "created_at": "Signed Up At",
            }
        )
        st.dataframe(users_df, use_container_width=True, hide_index=True)
        st.download_button(
            label="⬇️ Download Users (.csv)",
            data=users_df.to_csv(index=False).encode("utf-8"),
            file_name="registered_users.csv",
            mime="text/csv",
        )
    else:
        st.info("No accounts registered yet. New sign-ups will appear here.")

# ---------------------------------------------------------------------------
# Tab 1: AI Call Logs
# ---------------------------------------------------------------------------
with tab_logs:
    summary = summarize_ai_calls()

    if not summary["exists"]:
        st.info("No AI calls logged yet. Logs appear here after the first Auto-Fill or Personalized Explanation attempt.")
    else:
        # Summary metrics
        parse_stats = summary["by_operation"].get("parse", {})
        narrative_stats = summary["by_operation"].get("narrative", {})

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Total Calls Logged", summary["total_calls"])
        m2.metric(
            "Auto-Fill Success Rate",
            f"{parse_stats.get('success_rate', 0) * 100:.0f}%" if parse_stats.get("attempted") else "n/a",
            f"{parse_stats.get('success', 0)} / {parse_stats.get('attempted', 0)} attempts",
        )
        m3.metric(
            "Narrative Success Rate",
            f"{narrative_stats.get('success_rate', 0) * 100:.0f}%" if narrative_stats.get("attempted") else "n/a",
            f"{narrative_stats.get('success', 0)} / {narrative_stats.get('attempted', 0)} attempts",
        )
        total_skipped = sum(b.get("skipped", 0) for b in summary["by_operation"].values())
        m4.metric("Total Skipped (no key / empty input)", total_skipped)

        last_error = summary.get("last_error")
        if last_error:
            st.error(f"Most recent failure ({last_error.get('ts')}): {last_error.get('error', 'unknown')}")

        # Per-user usage breakdown. The log stores only numeric user ids; the
        # names/emails below come from the accounts table, joined here for display.
        by_user = summary.get("by_user") or {}
        if by_user:
            users_by_id = {u["id"]: u for u in users}
            user_rows = []
            for uid, counts in sorted(by_user.items(), key=lambda kv: (-kv[1]["total"], str(kv[0]))):
                account = users_by_id.get(int(uid)) if str(uid).isdigit() else None
                if account:
                    label = f"{account['name']} (#{uid})"
                elif str(uid) == "anonymous":
                    label = "Anonymous (calls made before user tracking)"
                else:
                    label = f"Deleted user #{uid}"
                user_rows.append(
                    {
                        "User": label,
                        "Email": account["email"] if account else "-",
                        "Role": account["role"] if account else "-",
                        "Total Calls": counts["total"],
                        "Successes": counts["success"],
                        "Failures": counts["failed"],
                        "Skipped": counts["skipped"],
                    }
                )
            section_header("👤", "Calls by User", "AI usage attributed to accounts via their numeric ids only.")
            st.dataframe(pd.DataFrame(user_rows), use_container_width=True, hide_index=True)

        st.divider()

        # Full log table with filters
        all_calls = read_ai_calls()
        df = pd.DataFrame(all_calls)

        if not df.empty:
            section_header("📋", "Call Log", "Every AI request, filterable by operation and status.")

            fc1, fc2 = st.columns(2)
            ops = ["All"] + sorted(df["operation"].dropna().unique().tolist())
            statuses = ["All"] + sorted(df["status"].dropna().unique().tolist())
            op_filter = fc1.selectbox("Filter by Operation", ops)
            status_filter = fc2.selectbox("Filter by Status", statuses)

            filtered = df.copy()
            if op_filter != "All":
                filtered = filtered[filtered["operation"] == op_filter]
            if status_filter != "All":
                filtered = filtered[filtered["status"] == status_filter]

            display_cols = [c for c in [
                "ts", "user_id", "operation", "status", "latency_ms", "model_used",
                "holdings_detected", "holdings_dropped", "goals_detected", "error",
            ] if c in filtered.columns]

            st.dataframe(
                filtered[display_cols].sort_values("ts", ascending=False).reset_index(drop=True),
                use_container_width=True,
            )
            st.caption(f"Showing {len(filtered)} of {len(df)} records · Raw file: `{LOG_PATH}`")

            # Download full log as CSV
            st.download_button(
                label="⬇️ Download Full Log (.csv)",
                data=df[display_cols].to_csv(index=False).encode("utf-8"),
                file_name="ai_call_log.csv",
                mime="text/csv",
            )

            # Latency chart
            if "latency_ms" in df.columns and df["latency_ms"].notna().any():
                section_header("⏱️", "Latency Over Time", "Response times for every logged AI call.")
                lat_df = df[["ts", "operation", "latency_ms"]].dropna(subset=["latency_ms"]).copy()
                lat_df["latency_ms"] = pd.to_numeric(lat_df["latency_ms"], errors="coerce")
                fig = go.Figure()
                for op in lat_df["operation"].unique():
                    subset = lat_df[lat_df["operation"] == op]
                    fig.add_trace(go.Scatter(x=subset["ts"], y=subset["latency_ms"], mode="lines+markers", name=op))
                fig.update_layout(
                    yaxis_title="Latency (ms)",
                    xaxis_title="Timestamp",
                    height=320,
                )
                chart_layout(fig)
                st.plotly_chart(fig, use_container_width=True)

        # Danger zone: clear logs
        st.divider()
        with st.expander("🗑️ Danger Zone — Clear Log File"):
            st.warning("This permanently deletes all logged AI call records from disk. This cannot be undone.")
            confirm = st.text_input("Type **DELETE** to confirm", key="confirm_delete")
            if st.button("Clear Log File", type="primary"):
                if confirm.strip() == "DELETE":
                    try:
                        os.remove(LOG_PATH)
                        st.success("Log file deleted.")
                        st.rerun()
                    except OSError as e:
                        st.error(f"Could not delete: {e}")
                else:
                    st.error("Type DELETE exactly to confirm.")

# ---------------------------------------------------------------------------
# Tab 2: Market Data
# ---------------------------------------------------------------------------
with tab_market:
    section_header("📈", "Capital Market Assumptions", "The expected returns, volatilities and correlations driving every plan.")

    # Try live cache first, fall back to defaults
    cached = _load_fresh_cache()
    if cached:
        exp_ret, cov_mat, source = cached
        st.success(f"Source: {source}")
    else:
        exp_ret, cov_mat, source = get_default_cmas()
        st.info(f"Source: {source} (no fresh live cache)")

    c1, c2 = st.columns(2)

    with c1:
        st.markdown("**Expected Annual Returns**")
        ret_df = exp_ret.reset_index()
        ret_df.columns = ["Asset Class", "Expected Return"]
        ret_df["Expected Return"] = ret_df["Expected Return"].map(lambda x: f"{x * 100:.2f}%")
        st.dataframe(ret_df, use_container_width=True, hide_index=True)

    with c2:
        st.markdown("**Annual Volatilities (diagonal of covariance matrix)**")
        vols = pd.Series(
            {ac: np.sqrt(cov_mat.loc[ac, ac]) for ac in ASSET_CLASSES},
            name="Volatility",
        )
        vol_df = vols.reset_index()
        vol_df.columns = ["Asset Class", "Volatility"]
        vol_df["Volatility"] = vol_df["Volatility"].map(lambda x: f"{x * 100:.2f}%")
        st.dataframe(vol_df, use_container_width=True, hide_index=True)

    # Correlation heatmap
    st.markdown("**Correlation Matrix**")
    stds = np.sqrt(np.diag(cov_mat.values))
    corr_mat = cov_mat.values / np.outer(stds, stds)
    corr_df = pd.DataFrame(corr_mat, index=ASSET_CLASSES, columns=ASSET_CLASSES)

    fig = go.Figure(data=go.Heatmap(
        z=corr_df.values,
        x=corr_df.columns.tolist(),
        y=corr_df.index.tolist(),
        colorscale="RdBu",
        zmid=0,
        zmin=-1,
        zmax=1,
        text=np.round(corr_df.values, 2),
        texttemplate="%{text}",
        colorbar=dict(title="Correlation"),
    ))
    fig.update_layout(height=400)
    chart_layout(fig)
    st.plotly_chart(fig, use_container_width=True)

    # Covariance matrix raw
    with st.expander("Raw Covariance Matrix"):
        st.dataframe(cov_mat.style.format("{:.6f}"), use_container_width=True)

# ---------------------------------------------------------------------------
# Tab 3: System Info
# ---------------------------------------------------------------------------
with tab_system:
    section_header("🖥️", "Environment", "Runtime versions and configuration at a glance.")

    import platform
    import streamlit

    info = {
        "Python Version": platform.python_version(),
        "Streamlit Version": streamlit.__version__,
        "Platform": platform.platform(),
        "Log File": LOG_PATH,
        "Log File Exists": str(os.path.exists(LOG_PATH)),
        "Log File Size": f"{os.path.getsize(LOG_PATH):,} bytes" if os.path.exists(LOG_PATH) else "n/a",
        "Users DB": DB_PATH,
        "AI Key Configured": "Yes" if os.environ.get("GEMINI_API_KEY") else "No",
        "Gemini Model Override": os.environ.get("GEMINI_MODEL") or "(using default)",
    }

    st.table(pd.DataFrame(info.items(), columns=["Key", "Value"]))

    # Installed packages relevant to this project
    section_header("📦", "Key Package Versions")
    packages = ["streamlit", "pandas", "numpy", "scipy", "plotly", "yfinance", "google.generativeai"]
    rows = []
    for pkg in packages:
        try:
            import importlib.metadata
            version = importlib.metadata.version(pkg.replace(".", "-").replace("google-generativeai", "google-generativeai"))
        except Exception:
            version = "not found"
        rows.append({"Package": pkg, "Version": version})
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
