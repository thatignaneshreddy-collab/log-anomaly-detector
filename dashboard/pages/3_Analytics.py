"""
3_Analytics.py

Deeper analytical views: anomaly score distribution, log volume
over time, anomalies by hour-of-day, and the most frequent
anomalous message patterns.
"""

import os
import sys

import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.join(PROJECT_ROOT, "ml"))

from storage import (
    fetch_score_distribution,
    fetch_volume_over_time,
    fetch_hourly_anomaly_counts,
    fetch_top_anomalous_messages,
    fetch_summary,
    init_db,
)
from auth_helper import require_auth, render_sidebar_user_info

st.set_page_config(page_title="Analytics", page_icon="Analytics", layout="wide")

init_db()
require_auth()
render_sidebar_user_info()

st.title("Analytics")
st.caption("Deeper analysis of model behavior and log patterns over time.")

summary = fetch_summary()
if summary["total_logs"] == 0:
    st.info("No data yet. Start the producer and consumer to see analytics here.")
    st.stop()

# --- Score distribution histogram ---
st.subheader("Anomaly score distribution")
st.caption("Shows how confidently the model separates normal from anomalous logs. "
           "A clear gap between two humps indicates confident separation.")
scores = fetch_score_distribution(limit=5000)
if scores:
    fig1 = px.histogram(x=scores, nbins=40, labels={"x": "Anomaly score"})
    fig1.add_vline(x=0, line_dash="dash", line_color="gray",
                    annotation_text="decision boundary", annotation_position="top")
    fig1.update_layout(height=320, margin=dict(l=10, r=10, t=30, b=10), showlegend=False)
    st.plotly_chart(fig1, use_container_width=True)

st.divider()

# --- Volume over time ---
st.subheader("Log volume over time")
volume = fetch_volume_over_time(limit=3000)
if volume:
    vdf = pd.DataFrame(volume)
    fig2 = go.Figure()
    fig2.add_trace(go.Scatter(x=vdf["bucket"], y=vdf["total"], name="Total logs",
                               mode="lines", line=dict(color="#0D9488")))
    fig2.add_trace(go.Scatter(x=vdf["bucket"], y=vdf["anomalies"], name="Anomalies",
                               mode="lines", line=dict(color="#EF4444")))
    fig2.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10),
                        legend=dict(orientation="h", yanchor="bottom", y=1.02))
    st.plotly_chart(fig2, use_container_width=True)
else:
    st.info("Not enough data yet for a volume trend.")

st.divider()

# --- Anomalies by hour of day ---
col_a, col_b = st.columns(2)

with col_a:
    st.subheader("Anomalies by hour of day")
    hourly = fetch_hourly_anomaly_counts()
    hdf = pd.DataFrame({"hour": list(hourly.keys()), "count": list(hourly.values())})
    fig3 = px.bar(hdf, x="hour", y="count", labels={"hour": "Hour (UTC)", "count": "Anomalies"})
    fig3.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10))
    st.plotly_chart(fig3, use_container_width=True)

with col_b:
    st.subheader("Top anomalous message patterns")
    top_msgs = fetch_top_anomalous_messages(limit=8)
    if top_msgs:
        tdf = pd.DataFrame(top_msgs)
        tdf["short"] = tdf["message"].str.slice(0, 45) + "..."
        fig4 = px.bar(tdf, x="count", y="short", orientation="h",
                      labels={"count": "Occurrences", "short": ""})
        fig4.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10),
                            yaxis=dict(autorange="reversed"))
        st.plotly_chart(fig4, use_container_width=True)
    else:
        st.info("No anomalies recorded yet.")