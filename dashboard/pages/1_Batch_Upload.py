"""
1_📁_Batch_Upload.py

Streamlit page for SRS Section 4.2.2 (Batch Log Upload) and
4.4.3 (Batch Analysis).

Lets the user upload a CSV or TXT file of historical logs.
Each line is run through the SAME preprocessing + Isolation
Forest model used by the live Kafka consumer, so batch and
real-time predictions are guaranteed to be consistent.

Results are persisted to the same SQLite store, so the main
dashboard's stats and 'Recent alerts' panel will reflect any
anomalies found here too.
"""

import os
import sys

import pandas as pd
import streamlit as st

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.join(PROJECT_ROOT, "ml"))

from batch_processor import parse_csv_bytes, parse_txt_bytes, process_batch
from auth_helper import require_auth, render_sidebar_user_info

st.set_page_config(page_title="Batch Upload", page_icon="📁", layout="wide")

# Batch upload requires developer or admin role (viewers get read-only).
require_auth(allowed_roles=["admin", "developer"])
render_sidebar_user_info()

st.title("📁 Batch Log Upload")
st.caption(
    "Upload a historical log file (CSV or TXT). Each entry is processed "
    "through the same Isolation Forest model the live pipeline uses."
)

uploaded_file = st.file_uploader(
    "Choose a log file",
    type=["csv", "txt"],
    help=(
        "CSV: columns must include 'message'; optional 'timestamp' and 'level'.\n"
        "TXT: one log line per row; level inferred from ERROR/WARNING keywords."
    ),
)

if uploaded_file is not None:
    file_bytes = uploaded_file.read()
    file_extension = uploaded_file.name.lower().rsplit(".", 1)[-1]

    st.write(f"**File:** `{uploaded_file.name}` ({len(file_bytes):,} bytes)")

    try:
        if file_extension == "csv":
            logs = parse_csv_bytes(file_bytes)
        elif file_extension == "txt":
            logs = parse_txt_bytes(file_bytes)
        else:
            st.error(f"Unsupported file extension: .{file_extension}")
            st.stop()
    except Exception as e:
        st.error(f"Failed to parse file: {e}")
        st.stop()

    st.info(f"Parsed **{len(logs):,}** log entries. Click below to process them.")

    if st.button("🚀 Process batch", type="primary"):
        with st.spinner(f"Processing {len(logs):,} logs..."):
            summary = process_batch(logs, persist=True)

        st.success(
            f"Done! Processed **{summary['total_processed']:,}** logs, "
            f"flagged **{summary['total_anomalies']:,}** as anomalies "
            f"({summary['total_anomalies'] / summary['total_processed'] * 100:.1f}%)."
        )

        # Display the results table -- anomalies highlighted
        results_df = pd.DataFrame(summary["results"])
        results_df["score"] = results_df["score"].map(lambda s: f"{s:+.3f}")
        results_df.insert(0, "", results_df["is_anomaly"].map({True: "🚨", False: ""}))
        results_df = results_df.drop(columns=["is_anomaly"])
        results_df.columns = ["", "Timestamp", "Level", "Message", "Score"]

        st.subheader("Results")
        st.dataframe(results_df, hide_index=True, use_container_width=True, height=500)

        # Download button -- exports results as CSV
        # (This also satisfies part of SRS 4.7 -- reporting / export.)
        csv_export = pd.DataFrame(summary["results"]).to_csv(index=False).encode("utf-8")
        st.download_button(
            "💾 Download results as CSV",
            data=csv_export,
            file_name=f"batch_results_{uploaded_file.name}.csv",
            mime="text/csv",
        )

        st.caption(
            "Results have also been saved to the shared database, so the main "
            "Dashboard page will reflect them in its summary stats and alerts panel."
        )