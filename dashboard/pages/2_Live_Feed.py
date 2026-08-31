"""
2_Live_Feed.py

Full, filterable, paginated log table. Separated from the Overview
page so the main dashboard stays lightweight while this page can
scale to browsing thousands of rows.
"""

import os
import sys

import pandas as pd
import streamlit as st

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.join(PROJECT_ROOT, "ml"))

from storage import fetch_paginated, init_db
from auth_helper import require_auth, render_sidebar_user_info

st.set_page_config(page_title="Live Feed", page_icon="📋", layout="wide")

init_db()
require_auth()
render_sidebar_user_info()

st.title("Live Feed")
st.caption("Full log history with filtering and pagination.")

col1, col2, col3, col4 = st.columns([1.2, 1, 1, 1])
with col1:
    level_filter = st.selectbox("Level", ["All", "INFO", "WARNING", "ERROR"])
with col2:
    anomaly_only = st.checkbox("Anomalies only", value=False)
with col3:
    page_size = st.selectbox("Rows per page", [25, 50, 100], index=0)
with col4:
    auto_refresh = st.checkbox("Auto-refresh", value=False)

if "live_feed_page" not in st.session_state:
    st.session_state["live_feed_page"] = 0

results, total = fetch_paginated(
    offset=st.session_state["live_feed_page"] * page_size,
    limit=page_size,
    level=level_filter,
    anomaly_only=anomaly_only,
)

total_pages = max(1, (total + page_size - 1) // page_size)
st.session_state["live_feed_page"] = min(st.session_state["live_feed_page"], total_pages - 1)

st.write(f"**{total:,}** matching results -- page **{st.session_state['live_feed_page'] + 1}** of **{total_pages:,}**")

if not results:
    st.info("No matching logs.")
else:
    df = pd.DataFrame(results)
    df_display = df[["timestamp", "level", "message", "score", "is_anomaly"]].copy()
    df_display.insert(0, "", df_display["is_anomaly"].map({True: "ANOMALY", False: ""}))
    df_display["score"] = df_display["score"].map(lambda s: f"{s:+.3f}")
    df_display = df_display.drop(columns=["is_anomaly"])
    df_display.columns = ["", "Timestamp", "Level", "Message", "Score"]
    st.dataframe(df_display, hide_index=True, use_container_width=True, height=560)

pcol1, pcol2, pcol3 = st.columns([1, 2, 1])
with pcol1:
    if st.button("Previous", disabled=st.session_state["live_feed_page"] <= 0):
        st.session_state["live_feed_page"] -= 1
        st.rerun()
with pcol3:
    if st.button("Next", disabled=st.session_state["live_feed_page"] >= total_pages - 1):
        st.session_state["live_feed_page"] += 1
        st.rerun()

if auto_refresh:
    import time
    time.sleep(3)
    st.rerun()