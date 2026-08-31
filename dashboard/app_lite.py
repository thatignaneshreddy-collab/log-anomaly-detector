"""
app_lite.py

A deliberately lightweight version of the dashboard, built to test
whether pandas' groupby/dt.floor resampling and Plotly's chart
rendering are the cause of repeated container segfaults (exit 139)
that happen specifically right after login (the first point heavy
numpy/pandas computation actually runs).

This version avoids pandas DataFrame construction and Plotly
entirely -- aggregation is done with plain Python, and charts use
Streamlit's built-in st.bar_chart with simple dict input instead.
"""

import os
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime

import streamlit as st

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(PROJECT_ROOT, "ml"))

from storage import fetch_recent, fetch_recent_anomalies, fetch_summary, init_db
from auth_helper import require_auth, render_sidebar_user_info

REFRESH_INTERVAL_SECONDS = 3

st.set_page_config(page_title="Log Anomaly Detection (Lite)", page_icon="🛡️", layout="wide")

init_db()
require_auth()
render_sidebar_user_info()

st.title("🛡️ Log Anomaly Detection Dashboard (Lite)")
st.caption(f"Lightweight build -- no pandas/Plotly. Auto-refreshes every {REFRESH_INTERVAL_SECONDS}s.")

summary = fetch_summary()
total = summary["total_logs"]
anomalies = summary["total_anomalies"]
anomaly_rate = (anomalies / total * 100) if total > 0 else 0.0

col1, col2, col3, col4 = st.columns(4)
col1.metric("Total logs processed", f"{total:,}")
col2.metric("Anomalies detected", f"{anomalies:,}")
col3.metric("Anomaly rate", f"{anomaly_rate:.1f}%")
col4.metric("Refresh interval", f"{REFRESH_INTERVAL_SECONDS}s")

st.subheader("🚨 Recent alerts")
recent_anomalies = fetch_recent_anomalies(limit=10)
if not recent_anomalies:
    st.success("No anomalies detected yet.")
else:
    for a in recent_anomalies:
        st.error(f"**{a['level']}** | score `{a['score']:+.3f}` | `{a['timestamp']}`  \n{a['message']}")

st.divider()

st.subheader("Recent logs")
recent = fetch_recent(limit=50)

if not recent:
    st.info("No logs yet.")
else:
    # Plain-Python table rows -- no pandas DataFrame construction.
    table_rows = []
    for r in recent:
        table_rows.append({
            "": "🚨" if r["is_anomaly"] else "",
            "Timestamp": r["timestamp"],
            "Level": r["level"],
            "Message": r["message"],
            "Score": f"{r['score']:+.3f}",
        })
    st.table(table_rows)

    # Trend: plain Python counting instead of pandas groupby + dt.floor
    st.subheader("Anomaly trend")
    bucket_counts = defaultdict(int)
    for r in recent:
        if not r["is_anomaly"]:
            continue
        try:
            dt = datetime.fromisoformat(r["timestamp"])
            bucket_key = dt.strftime("%H:%M:%S")  # coarse label, no numpy resampling
        except (ValueError, TypeError):
            bucket_key = "unknown"
        bucket_counts[bucket_key] += 1

    if bucket_counts:
        st.bar_chart(dict(sorted(bucket_counts.items())))
    else:
        st.caption("No anomalies in the recent window to chart.")

    # Level breakdown: plain Counter instead of pandas + Plotly pie
    st.subheader("Log level breakdown")
    by_level = summary["by_level"]
    if by_level:
        st.bar_chart(by_level)

time.sleep(REFRESH_INTERVAL_SECONDS)
st.rerun()