"""
4_User_Management.py

Admin-only page listing all registered users and their roles.
Demonstrates RBAC enforcement directly in the UI: only the admin
role can even see this page's real content.
"""

import os
import sys

import streamlit as st

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.join(PROJECT_ROOT, "ml"))

from auth_storage import init_auth_db, list_users
from auth_helper import require_auth, render_sidebar_user_info

st.set_page_config(page_title="User Management", page_icon="Admin", layout="wide")

init_auth_db()
require_auth(allowed_roles=["admin"])
render_sidebar_user_info()

st.title("User Management")
st.caption("Admin-only. Lists all registered users and their assigned role.")

users = list_users()

if not users:
    st.info("No users found.")
else:
    role_colors = {"admin": "green", "developer": "blue", "viewer": "orange"}
    for u in users:
        color = role_colors.get(u["role"], "gray")
        st.markdown(f"**{u['username']}** &nbsp;&nbsp; :{color}[{u['role']}]")
        st.divider()

st.caption(
    "Password hashes and salts are never displayed here or anywhere in the UI. "
    "User creation/deletion is not yet implemented in this interface -- "
    "see the project's future-work notes."
)