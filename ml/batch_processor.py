"""
batch_processor.py

Processes a batch of historical log entries through the same
preprocessing + Isolation Forest pipeline used by the live
Kafka consumer (SRS Sections 4.2.2 -- Batch Log Upload, and
4.4.3 -- Batch Analysis).

This module is UI-agnostic -- it takes a list of log dicts and
returns processed results. The Streamlit batch-upload page
(dashboard/pages/...) is a thin wrapper around it; the same
function could be called from the API or a CLI later.

By reusing build_feature_vector() and the same trained model,
batch and real-time predictions are guaranteed consistent --
the same log produces the same prediction regardless of how
it entered the system.
"""

import os
import io
import pickle
import csv
from datetime import datetime, timezone

import pandas as pd

from preprocessing import load_tfidf_vectorizer, build_feature_vector
from storage import save_result

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, "models", "isolation_forest.pkl")

# Module-level model / vectorizer caching: load once on first use,
# reuse on subsequent calls. Important because pickle.load() reads
# from disk each call and we don't want that on every batch upload.
_model = None
_vectorizer = None


def _get_model_and_vectorizer():
    global _model, _vectorizer
    if _model is None:
        with open(MODEL_PATH, "rb") as f:
            _model = pickle.load(f)
    if _vectorizer is None:
        _vectorizer = load_tfidf_vectorizer()
    return _model, _vectorizer


def parse_csv_bytes(file_bytes: bytes) -> list[dict]:
    """
    Parses a CSV file's bytes into a list of log dicts.
    Expected columns: timestamp, level, message (case-insensitive).
    Missing timestamps default to current UTC.
    Missing levels default to 'INFO'.
    """
    df = pd.read_csv(io.BytesIO(file_bytes))
    df.columns = [c.lower().strip() for c in df.columns]

    if "message" not in df.columns:
        raise ValueError(
            "CSV is missing the required 'message' column. "
            f"Got columns: {list(df.columns)}"
        )

    logs = []
    for _, row in df.iterrows():
        logs.append({
            "timestamp": str(row.get("timestamp")) if "timestamp" in df.columns and pd.notna(row.get("timestamp")) else datetime.now(timezone.utc).isoformat(),
            "level": str(row.get("level")).upper() if "level" in df.columns and pd.notna(row.get("level")) else "INFO",
            "message": str(row.get("message", "")),
        })
    return logs


def parse_txt_bytes(file_bytes: bytes) -> list[dict]:
    """
    Parses a plain text file into log dicts. Each non-empty line
    becomes one log entry. Level is inferred from keywords in the
    line (ERROR/WARN/INFO) and defaults to INFO.

    Timestamp defaults to current UTC since plain logs may not have
    a standard format we can parse reliably.
    """
    text = file_bytes.decode("utf-8", errors="replace")
    logs = []

    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue

        upper = line.upper()
        if "ERROR" in upper:
            level = "ERROR"
        elif "WARNING" in upper or "WARN" in upper:
            level = "WARNING"
        else:
            level = "INFO"

        logs.append({
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": level,
            "message": line,
        })
    return logs


def process_batch(logs: list[dict], persist: bool = True) -> dict:
    """
    Runs a list of log dicts through the model. Saves each result
    to the shared SQLite store if persist=True.

    Returns a summary dict with the processed results so the
    UI can display them immediately.
    """
    model, vectorizer = _get_model_and_vectorizer()

    results = []
    anomaly_count = 0

    for log in logs:
        feature_vector = build_feature_vector(log, vectorizer)
        prediction = model.predict([feature_vector])[0]
        score = float(model.decision_function([feature_vector])[0])
        is_anomaly = bool(prediction == -1)

        result = {
            "timestamp": log["timestamp"],
            "level": log["level"],
            "message": log["message"],
            "is_anomaly": is_anomaly,
            "score": score,
        }
        results.append(result)
        if is_anomaly:
            anomaly_count += 1

        if persist:
            save_result(result)

    return {
        "total_processed": len(results),
        "total_anomalies": anomaly_count,
        "results": results,
    }