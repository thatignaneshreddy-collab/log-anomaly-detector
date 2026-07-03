"""
app.py

Streamlit dashboard for the Log Anomaly Detection System.

Reads from the same SQLite database the consumer writes to,
showing live logs, anomaly highlights, summary metrics, and
trends over time.

Maps to SRS Section 4.6.1 (Real-Time Monitoring Dashboard)
and 4.6.2 (Historical Analysis Dashboard).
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

REFRESH_INTERVAL_SECONDS = 3

st.set_page_config(
    page_title="Log Anomaly Detection",
    page_icon="🛡️",
    layout="wide",
)

init_db()

from auth_helper import require_auth, render_sidebar_user_info

require_auth()  # blocks the page until user is logged in
render_sidebar_user_info()

st.title("🛡️ Log Anomaly Detection Dashboard")
st.caption(
    "Live view of logs being processed by the Kafka consumer + Isolation Forest model. "
    f"Auto-refreshes every {REFRESH_INTERVAL_SECONDS}s."
)

# --- Summary tiles ---
summary = fetch_summary()
total = summary["total_logs"]
anomalies = summary["total_anomalies"]
anomaly_rate = (anomalies / total * 100) if total > 0 else 0.0

col1, col2, col3, col4 = st.columns(4)
col1.metric("Total logs processed", f"{total:,}")
col2.metric("Anomalies detected", f"{anomalies:,}")
col3.metric("Anomaly rate", f"{anomaly_rate:.1f}%")
col4.metric("Refresh interval", f"{REFRESH_INTERVAL_SECONDS}s")

# --- Export full results as CSV (SRS Section 4.7 -- Reporting) ---
# Exporting the entire database, not just the recent feed, so this
# satisfies the "periodic auditing report" use case from the SRS.
all_results = fetch_all()
if all_results:
    import pandas as _pd
    full_csv = _pd.DataFrame(all_results).to_csv(index=False).encode("utf-8")
    st.download_button(
        "💾 Download full results as CSV",
        data=full_csv,
        file_name="log_anomaly_results.csv",
        mime="text/csv",
        help=f"Exports all {len(all_results):,} stored log results.",
    )

# --- Recent Alerts panel ---
# Shows the most recent anomalies prominently so they're visually
# obvious regardless of whether the email alert channel succeeded.
st.subheader("🚨 Recent alerts")

recent_anomalies = fetch_recent_anomalies(limit=10)

if not recent_anomalies:
    st.success("No anomalies detected yet.")
else:
    for a in recent_anomalies:
        st.error(
            f"**{a['level']}** | score `{a['score']:+.3f}` | "
            f"`{a['timestamp']}`  \n{a['message']}"
        )

st.divider()

# --- Recent logs feed ---
st.subheader("Recent logs")
recent = fetch_recent(limit=50)

if not recent:
    st.info("No logs yet. Start the producer and consumer to see data here.")
else:
    df = pd.DataFrame(recent)

    df_display = df[["timestamp", "level", "message", "score", "is_anomaly"]].copy()
    df_display.insert(0, "", df_display["is_anomaly"].map({True: "🚨", False: ""}))
    df_display["score"] = df_display["score"].map(lambda s: f"{s:+.3f}")
    df_display = df_display.drop(columns=["is_anomaly"])
    df_display.columns = ["", "Timestamp", "Level", "Message", "Score"]

    st.dataframe(df_display, hide_index=True, use_container_width=True, height=400)

    # --- Anomaly count over time chart ---
    st.subheader("Anomaly trend")

    df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
    df = df.dropna(subset=["timestamp"])

    if not df.empty:
        df["bucket"] = df["timestamp"].dt.floor("10s")
        trend = (
            df.groupby("bucket")["is_anomaly"]
            .sum()
            .reset_index()
            .rename(columns={"is_anomaly": "anomalies", "bucket": "time"})
            .sort_values("time")
        )

        fig = px.bar(
            trend,
            x="time",
            y="anomalies",
            title="Anomalies per 10-second window (recent 50 logs)",
        )
        fig.update_layout(height=300, margin=dict(l=10, r=10, t=40, b=10))
        st.plotly_chart(fig, use_container_width=True)

    # --- Log level breakdown ---
    st.subheader("Log level breakdown")
    by_level = summary["by_level"]
    if by_level:
        level_df = pd.DataFrame(
            [{"level": k, "count": v} for k, v in by_level.items()]
        )
        fig2 = px.pie(level_df, names="level", values="count", hole=0.4)
        fig2.update_layout(height=300, margin=dict(l=10, r=10, t=10, b=10))
        st.plotly_chart(fig2, use_container_width=True)

time.sleep(REFRESH_INTERVAL_SECONDS)
st.rerun()