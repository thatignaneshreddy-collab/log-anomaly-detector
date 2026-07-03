"""
auth_storage.py

Manages users and sessions in the same SQLite database used for
log results. Kept in a separate module from storage.py so auth
logic is cleanly isolated from log/prediction storage.

Tables:
  users     -- username, salted password hash, role
  sessions  -- token -> username + expiry

Three demo users are seeded on first startup (admin, developer,
viewer) with documented passwords -- see README for credentials.
In production, users would be managed via a proper admin flow.
"""

import os
import sqlite3
from datetime import datetime, timezone, timedelta

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(os.path.dirname(BASE_DIR), "data")
DB_PATH = os.path.join(DATA_DIR, "results.db")


def _connect():
    os.makedirs(DATA_DIR, exist_ok=True)
    return sqlite3.connect(DB_PATH, check_same_thread=False)


def init_auth_db():
    """
    Creates users and sessions tables if they don't exist,
    then seeds the three demo users if the users table is empty.
    Safe to call multiple times.
    """
    conn = _connect()
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                username TEXT PRIMARY KEY,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                role TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                token TEXT PRIMARY KEY,
                username TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                FOREIGN KEY (username) REFERENCES users(username)
            )
        """)
        conn.commit()

        # Seed demo users if the table is empty
        count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if count == 0:
            # Import here to avoid a circular import: auth.py uses auth_storage
            from auth import hash_password, generate_salt

            demo_users = [
                ("admin",     "Admin@2026", "admin"),
                ("developer", "Dev@2026",   "developer"),
                ("viewer",    "View@2026",  "viewer"),
            ]

            for username, password, role in demo_users:
                salt = generate_salt()
                pw_hash = hash_password(password, salt)
                conn.execute(
                    "INSERT INTO users (username, password_hash, salt, role) VALUES (?, ?, ?, ?)",
                    (username, pw_hash, salt, role)
                )
            conn.commit()
            print(f"[auth_storage] Seeded {len(demo_users)} demo users.")
    finally:
        conn.close()


def get_user(username: str):
    """Returns the user row as a dict, or None if not found."""
    conn = _connect()
    try:
        row = conn.execute(
            "SELECT username, password_hash, salt, role FROM users WHERE username = ?",
            (username,)
        ).fetchone()
    finally:
        conn.close()

    if not row:
        return None
    return {
        "username": row[0],
        "password_hash": row[1],
        "salt": row[2],
        "role": row[3],
    }


def list_users():
    """Returns all users (admin-only endpoint)."""
    conn = _connect()
    try:
        rows = conn.execute(
            "SELECT username, role FROM users ORDER BY username"
        ).fetchall()
    finally:
        conn.close()
    return [{"username": r[0], "role": r[1]} for r in rows]


def create_session(username: str, token: str, ttl_hours: int = 8):
    """Creates a new session token valid for ttl_hours."""
    expires_at = datetime.now(timezone.utc) + timedelta(hours=ttl_hours)
    conn = _connect()
    try:
        conn.execute(
            "INSERT INTO sessions (token, username, expires_at) VALUES (?, ?, ?)",
            (token, username, expires_at.isoformat())
        )
        conn.commit()
    finally:
        conn.close()


def get_session(token: str):
    """
    Returns {username, role, expires_at} for a valid, non-expired
    token, or None if invalid/expired.
    """
    conn = _connect()
    try:
        row = conn.execute(
            """
            SELECT s.username, s.expires_at, u.role
            FROM sessions s
            JOIN users u ON u.username = s.username
            WHERE s.token = ?
            """,
            (token,)
        ).fetchone()
    finally:
        conn.close()

    if not row:
        return None

    expires_at = datetime.fromisoformat(row[1])
    if expires_at < datetime.now(timezone.utc):
        # Expired -- clean it up and treat as invalid
        delete_session(token)
        return None

    return {"username": row[0], "role": row[2], "expires_at": row[1]}


def delete_session(token: str):
    """Invalidates a session token (logout)."""
    conn = _connect()
    try:
        conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
        conn.commit()
    finally:
        conn.close()