"""
storage.py

Persists every processed log result to a local SQLite database.
This is the shared "results store" that the consumer writes to
and the dashboard reads from -- decoupling live processing from
visualization.

Matches SRS Section 7.3 (Results Storage) and supports historical
analysis (Section 4.6.2) and reporting (Section 4.7) for free,
since results are queryable SQL rows.
"""

import os
import sqlite3
from datetime import datetime, timezone

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(os.path.dirname(BASE_DIR), "data")
DB_PATH = os.path.join(DATA_DIR, "results.db")


def _connect():
    os.makedirs(DATA_DIR, exist_ok=True)
    return sqlite3.connect(DB_PATH, check_same_thread=False)


def init_db():
    conn = _connect()
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS log_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT,
                ingested_at TEXT,
                level TEXT,
                message TEXT,
                is_anomaly INTEGER,
                score REAL
            )
        """)
        conn.commit()
    finally:
        conn.close()


def save_result(result: dict):
    conn = _connect()
    try:
        conn.execute(
            """
            INSERT INTO log_results
                (timestamp, ingested_at, level, message, is_anomaly, score)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                result.get("timestamp"),
                datetime.now(timezone.utc).isoformat(),
                result.get("level"),
                result.get("message"),
                1 if result.get("is_anomaly") else 0,
                float(result.get("score", 0.0)),
            )
        )
        conn.commit()
    finally:
        conn.close()


def fetch_recent(limit: int = 100):
    conn = _connect()
    try:
        cur = conn.execute(
            """
            SELECT id, timestamp, ingested_at, level, message, is_anomaly, score
            FROM log_results
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,)
        )
        rows = cur.fetchall()
    finally:
        conn.close()

    return [
        {
            "id": r[0],
            "timestamp": r[1],
            "ingested_at": r[2],
            "level": r[3],
            "message": r[4],
            "is_anomaly": bool(r[5]),
            "score": r[6],
        }
        for r in rows
    ]


def fetch_recent_anomalies(limit: int = 10):
    """
    Returns the most recent N anomalies (newest first).
    Used by the dashboard's 'Recent Alerts' panel so detected
    anomalies are visually prominent regardless of whether the
    email alert channel succeeded.
    """
    conn = _connect()
    try:
        cur = conn.execute(
            """
            SELECT id, timestamp, ingested_at, level, message, score
            FROM log_results
            WHERE is_anomaly = 1
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,)
        )
        rows = cur.fetchall()
    finally:
        conn.close()

    return [
        {
            "id": r[0],
            "timestamp": r[1],
            "ingested_at": r[2],
            "level": r[3],
            "message": r[4],
            "score": r[5],
        }
        for r in rows
    ]

def fetch_all():
    """
    Returns ALL log results in the database (newest first).
    Used by the dashboard's CSV export -- distinct from
    fetch_recent() which is capped for the live feed.
    """
    conn = _connect()
    try:
        cur = conn.execute(
            """
            SELECT id, timestamp, ingested_at, level, message, is_anomaly, score
            FROM log_results
            ORDER BY id DESC
            """
        )
        rows = cur.fetchall()
    finally:
        conn.close()

    return [
        {
            "id": r[0],
            "timestamp": r[1],
            "ingested_at": r[2],
            "level": r[3],
            "message": r[4],
            "is_anomaly": bool(r[5]),
            "score": r[6],
        }
        for r in rows
    ]

def fetch_summary():
    conn = _connect()
    try:
        total = conn.execute("SELECT COUNT(*) FROM log_results").fetchone()[0]
        anomalies = conn.execute(
            "SELECT COUNT(*) FROM log_results WHERE is_anomaly = 1"
        ).fetchone()[0]
        by_level = conn.execute(
            "SELECT level, COUNT(*) FROM log_results GROUP BY level"
        ).fetchall()
    finally:
        conn.close()

    return {
        "total_logs": total,
        "total_anomalies": anomalies,
        "by_level": dict(by_level),
    }