"""Shared Streamlit auth gate: sign-up / sign-in for customers and admins.

Every protected page (frontend/pages/portfolio.py, frontend/pages/admin.py)
calls `render_auth_gate()` first; it renders the login/registration forms and
`st.stop()`s until a valid session exists, so no page logic leaks to
anonymous visitors. The signed-in user dict lives in
`st.session_state["auth_user"]`.

Sign-up asks for name, email, phone, password and a confirm-password field.
On a password mismatch only the two password fields are cleared — the name,
email and phone inputs keep their values so the user retries just the
password instead of the whole form.
"""

from __future__ import annotations

import os
import sys

import streamlit as st

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from backend.auth import (
    authenticate,
    ensure_admin_user,
    signup_user,
)

# Password widget keys cleared on a failed sign-up so only those retry.
_PW_KEYS = ("su_password", "su_confirm")
# Name/email/phone signup widget keys stay untouched on failure so the user
# does not have to retype the whole form — only the passwords.


def _admin_config() -> tuple[str | None, str | None]:
    """ADMIN_USERNAME / ADMIN_PASSWORD from env, falling back to secrets."""
    secrets_user = secrets_pw = None
    try:
        secrets_user = st.secrets.get("ADMIN_USERNAME")
        secrets_pw = st.secrets.get("ADMIN_PASSWORD")
    except Exception:
        pass
    return (
        os.environ.get("ADMIN_USERNAME") or secrets_user,
        os.environ.get("ADMIN_PASSWORD") or secrets_pw,
    )


def _flash(kind: str, message: str) -> None:
    """Queue a one-shot message shown above the forms on the next rerun."""
    st.session_state["auth_flash"] = (kind, message)


def _render_flash() -> None:
    flash = st.session_state.pop("auth_flash", None)
    if flash is not None:
        kind, message = flash
        (st.error if kind == "error" else st.success)(message)


def current_user() -> dict | None:
    return st.session_state.get("auth_user")


def logout() -> None:
    st.session_state.pop("auth_user", None)


def _render_signup_form() -> None:
    with st.form("signup_form", clear_on_submit=False):
        st.markdown("#### Create a customer account")
        name = st.text_input("Full Name", key="su_name", placeholder="e.g. Ayush Sharma")
        email = st.text_input("Email ID", key="su_email", placeholder="you@example.com")
        phone = st.text_input("Phone Number", key="su_phone", placeholder="9876543210")
        password = st.text_input("Password", type="password", key="su_password")
        confirm = st.text_input("Confirm Password", type="password", key="su_confirm")
        submitted = st.form_submit_button("Sign Up", type="primary", use_container_width=True)

    if not submitted:
        return

    if password != confirm:
        # Retry just the passwords; keep name/email/phone as typed.
        for key in _PW_KEYS:
            st.session_state.pop(key, None)
        _flash("error", "Passwords do not match. Please re-enter and confirm your password.")
        st.rerun()
        return

    user, error = signup_user(name, email, phone, password)
    if error:
        for key in _PW_KEYS:
            st.session_state.pop(key, None)
        _flash("error", error)
        st.rerun()
        return

    st.session_state["auth_user"] = user
    _flash("success", f"Welcome, {user['name']}! Your account has been created.")
    st.rerun()


def _render_login_form() -> None:
    with st.form("login_form", clear_on_submit=False):
        st.markdown("#### Sign in")
        identifier = st.text_input(
            "Email ID / Phone / Username", key="li_identifier", placeholder="you@example.com"
        )
        password = st.text_input("Password", type="password", key="li_password")
        submitted = st.form_submit_button("Login", type="primary", use_container_width=True)

    if not submitted:
        return

    user, error = authenticate(identifier, password)
    if error:
        st.session_state.pop("li_password", None)
        _flash("error", error)
        st.rerun()
        return

    st.session_state["auth_user"] = user
    st.rerun()


def render_auth_gate(required_role: str = "customer") -> dict:
    """Render the gate; returns the signed-in user or `st.stop()`s the page.

    required_role="admin" additionally rejects customer accounts so only the
    admin user can open the dashboard.
    """
    if required_role == "admin":
        admin_user, admin_pw = _admin_config()
        ensure_admin_user(admin_user, admin_pw)

    user = current_user()
    if user is None:
        _, center, _ = st.columns([1, 2, 1])
        with center:
            st.markdown("<br>", unsafe_allow_html=True)
            st.markdown(
                """
                <div style='text-align:center'>
                    <h1 style="margin-bottom:2px">🔐 Portfolio Advisor</h1>
                    <p style='color:#5B6472'>Sign in to unlock your personalized diagnosis and restructuring plan.</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
            _render_flash()
            with st.container(border=True):
                if required_role == "admin":
                    st.markdown("#### Admin Sign In")
                    _render_login_form()
                else:
                    tab_login, tab_signup = st.tabs(["Sign In", "Create Account"])
                    with tab_login:
                        _render_login_form()
                    with tab_signup:
                        _render_signup_form()
        st.stop()

    if required_role == "admin" and user.get("role") != "admin":
        st.error("This account does not have admin access. Sign in with the admin user.")
        if st.button("Logout", use_container_width=True):
            logout()
            st.rerun()
        st.stop()

    return user
