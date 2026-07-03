"""
auth_helper.py

Dashboard-side auth helpers. Handles login/logout by calling the
API, stores the resulting session token in Streamlit's per-user
session state, and provides `require_auth` for pages to guard
access.

This is the client side of the auth flow -- the API is the actual
authority. Even if the dashboard's protection were bypassed, the
API's require_auth would still reject unauthorized /predict calls.
This defense-in-depth is deliberate.
"""

import os
import requests
import streamlit as st

API_BASE = os.environ.get("API_BASE_URL", "http://localhost:8000")


def _api_login(username: str, password: str) -> dict | None:
    """Calls the API's /login endpoint. Returns response dict on success, None on failure."""
    try:
        resp = requests.post(
            f"{API_BASE}/login",
            json={"username": username, "password": password},
            timeout=5,
        )
        if resp.status_code == 200:
            return resp.json()
        return None
    except requests.exceptions.RequestException as e:
        st.error(f"Could not reach API: {e}")
        return None


def is_authenticated() -> bool:
    """True if the user has a token in this session."""
    return "auth_token" in st.session_state and st.session_state["auth_token"]


def current_user() -> dict | None:
    """Returns {username, role} if authenticated, else None."""
    if not is_authenticated():
        return None
    return {
        "username": st.session_state.get("auth_username"),
        "role": st.session_state.get("auth_role"),
    }


def login_form():
    """
    Renders a login form. On successful login, stores token + user
    in session state and reruns the page (so the caller re-checks
    authentication and moves past the login gate).
    """
    st.title("🔐 Log Anomaly Detection — Login")
    st.caption("Sign in to access the dashboard.")

    with st.form("login_form"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Sign in")

    if submitted:
        result = _api_login(username, password)
        if result is None:
            st.error("Invalid username or password.")
        else:
            st.session_state["auth_token"] = result["token"]
            st.session_state["auth_username"] = result["username"]
            st.session_state["auth_role"] = result["role"]
            st.success(f"Welcome, {result['username']} ({result['role']}).")
            st.rerun()


def logout():
    """Clears session-state auth keys."""
    for key in ("auth_token", "auth_username", "auth_role"):
        st.session_state.pop(key, None)


def require_auth(allowed_roles: list[str] | None = None):
    """
    Guard function. Call this at the TOP of every protected page.
    - If not authenticated, shows the login form and stops the rest
      of the page from rendering (st.stop()).
    - If authenticated but role isn't in allowed_roles, shows a
      "forbidden" message and stops.
    - Otherwise, does nothing (page renders normally).

    If allowed_roles is None, any authenticated user is allowed.
    """
    if not is_authenticated():
        login_form()
        st.stop()

    if allowed_roles is not None:
        user = current_user()
        if user["role"] not in allowed_roles:
            st.error(
                f"🚫 Access denied. This page requires one of {allowed_roles}. "
                f"You are logged in as **{user['username']}** ({user['role']})."
            )
            st.stop()


def render_sidebar_user_info():
    """
    Shows the currently logged-in user + a logout button in the sidebar.
    Call this after require_auth() so it only shows to authenticated users.
    """
    user = current_user()
    if user:
        st.sidebar.markdown(f"**Signed in as:** `{user['username']}`  \n**Role:** `{user['role']}`")
        if st.sidebar.button("Sign out"):
            logout()
            st.rerun()