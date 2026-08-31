"""
app.py

Overview page for the Log Anomaly Detection dashboard. Landing page
with headline KPIs, the live alerts panel, and a quick trend glance.
Deeper analysis lives on the dedicated Analytics page; the full
filterable log table lives on the Live Feed page.
"""

import os
import sys
import time

import pandas as pd
import streamlit as st
import plotly.express as px

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(PROJECT_ROOT, "ml"))

from storage import fetch_recent, fetch_recent_anomalies, fetch_summary, fetch_all, init_db
from auth_helper import require_auth, render_sidebar_user_info

REFRESH_INTERVAL_SECONDS = 3

st.set_page_config(page_title="Log Anomaly Detection", page_icon="🛡️", layout="wide")

init_db()
require_auth()
render_sidebar_user_info()

st.title("🛡️ Log Anomaly Detection — Overview")
st.caption(f"Live operational summary. Auto-refreshes every {REFRESH_INTERVAL_SECONDS}s. "
           "See **Live Feed** for the full filterable log table, or **Analytics** for deeper charts.")

# --- KPI cards ---
summary = fetch_summary()
total = summary["total_logs"]
anomalies = summary["total_anomalies"]
anomaly_rate = (anomalies / total * 100) if total > 0 else 0.0

recent_100 = fetch_recent(limit=100)
recent_anomaly_rate = (
    sum(1 for r in recent_100 if r["is_anomaly"]) / len(recent_100) * 100
    if recent_100 else 0.0
)
trend_delta = recent_anomaly_rate - anomaly_rate

col1, col2, col3, col4 = st.columns(4)
col1.metric("Total logs processed", f"{total:,}")
col2.metric("Anomalies detected", f"{anomalies:,}")
col3.metric(
    "Anomaly rate (overall)",
    f"{anomaly_rate:.1f}%",
    delta=f"{trend_delta:+.1f}% recent" if recent_100 else None,
    delta_color="inverse",
)
col4.metric("Refresh interval", f"{REFRESH_INTERVAL_SECONDS}s")

st.divider()

# --- Recent Alerts panel ---
st.subheader("🚨 Recent alerts")
recent_anomalies = fetch_recent_anomalies(limit=8)
if not recent_anomalies:
    st.success("No anomalies detected yet.")
else:
    for a in recent_anomalies:
        st.error(f"**{a['level']}** | score `{a['score']:+.3f}` | `{a['timestamp']}`  \n{a['message']}")

st.divider()

# --- Quick glance chart ---
st.subheader("Anomaly trend (last 100 logs)")
if recent_100:
    df = pd.DataFrame(recent_100)
    df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
    df = df.dropna(subset=["timestamp"])
    if not df.empty:
        df["bucket"] = df["timestamp"].dt.floor("10s")
        trend = (
            df.groupby("bucket")["is_anomaly"].sum().reset_index()
            .rename(columns={"is_anomaly": "anomalies", "bucket": "time"})
            .sort_values("time")
        )
        fig = px.area(trend, x="time", y="anomalies", title=None)
        fig.update_traces(line_color="#EF4444", fillcolor="rgba(239,68,68,0.15)")
        fig.update_layout(height=260, margin=dict(l=10, r=10, t=10, b=10))
        st.plotly_chart(fig, use_container_width=True)
else:
    st.info("No logs yet. Start the producer and consumer to see data here.")

# --- Full CSV export ---
if st.button("💾 Prepare full results CSV export"):
    all_results = fetch_all()
    if all_results:
        full_csv = pd.DataFrame(all_results).to_csv(index=False).encode("utf-8")
        st.download_button(
            "⬇️ Download CSV now",
            data=full_csv,
            file_name="log_anomaly_results.csv",
            mime="text/csv",
        )
    else:
        st.info("No results to export yet.")

time.sleep(REFRESH_INTERVAL_SECONDS)
st.rerun()