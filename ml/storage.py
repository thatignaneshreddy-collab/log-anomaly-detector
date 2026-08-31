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
    conn = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=10)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA busy_timeout=5000;")
    return conn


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
def fetch_paginated(offset: int = 0, limit: int = 25, level: str | None = None, anomaly_only: bool = False):
    """
    Returns a page of results plus the total matching row count, for
    the Live Feed page's filtering and pagination.
    """
    conn = _connect()
    try:
        where_clauses = []
        params = []
        if level and level != "All":
            where_clauses.append("level = ?")
            params.append(level)
        if anomaly_only:
            where_clauses.append("is_anomaly = 1")
        where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

        total = conn.execute(f"SELECT COUNT(*) FROM log_results {where_sql}", params).fetchone()[0]

        rows = conn.execute(
            f"""
            SELECT id, timestamp, ingested_at, level, message, is_anomaly, score
            FROM log_results
            {where_sql}
            ORDER BY id DESC
            LIMIT ? OFFSET ?
            """,
            params + [limit, offset],
        ).fetchall()
    finally:
        conn.close()

    results = [
        {
            "id": r[0], "timestamp": r[1], "ingested_at": r[2],
            "level": r[3], "message": r[4], "is_anomaly": bool(r[5]), "score": r[6],
        }
        for r in rows
    ]
    return results, total


def fetch_score_distribution(limit: int = 5000):
    """Returns raw anomaly scores (most recent N) for a histogram."""
    conn = _connect()
    try:
        rows = conn.execute(
            "SELECT score FROM log_results ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    finally:
        conn.close()
    return [r[0] for r in rows]


def fetch_volume_over_time(bucket_minutes: int = 1, limit: int = 2000):
    """
    Returns (time_bucket, total_count, anomaly_count) rows for a
    volume-over-time chart, bucketed by ingestion time.
    """
    conn = _connect()
    try:
        rows = conn.execute(
            f"""
            SELECT
                strftime('%Y-%m-%d %H:%M', ingested_at) AS bucket,
                COUNT(*) AS total,
                SUM(is_anomaly) AS anomalies
            FROM (SELECT * FROM log_results ORDER BY id DESC LIMIT ?)
            GROUP BY bucket
            ORDER BY bucket ASC
            """,
            (limit,),
        ).fetchall()
    finally:
        conn.close()
    return [{"bucket": r[0], "total": r[1], "anomalies": r[2] or 0} for r in rows]


def fetch_hourly_anomaly_counts():
    """Returns anomaly counts grouped by hour-of-day (0-23), across all data."""
    conn = _connect()
    try:
        rows = conn.execute(
            """
            SELECT CAST(strftime('%H', ingested_at) AS INTEGER) AS hour, COUNT(*) AS cnt
            FROM log_results
            WHERE is_anomaly = 1
            GROUP BY hour
            ORDER BY hour ASC
            """
        ).fetchall()
    finally:
        conn.close()
    counts = {h: 0 for h in range(24)}
    for hour, cnt in rows:
        if hour is not None:
            counts[hour] = cnt
    return counts


def fetch_top_anomalous_messages(limit: int = 10):
    """Returns the most frequent anomalous message patterns."""
    conn = _connect()
    try:
        rows = conn.execute(
            """
            SELECT message, COUNT(*) AS cnt
            FROM log_results
            WHERE is_anomaly = 1
            GROUP BY message
            ORDER BY cnt DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    finally:
        conn.close()
    return [{"message": r[0], "count": r[1]} for r in rows]