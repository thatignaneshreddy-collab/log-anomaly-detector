"""
alerting.py

Sends email alerts when anomalies are detected (SRS Sections 4.5.1
and 4.5.2).

Two alert types:
  1. Per-anomaly alerts -- one email per anomaly, with a time
     cooldown to prevent spam from rapid-fire detections (4.5.1).
  2. Threshold-based burst alerts -- if N or more anomalies occur
     within a sliding time window, send a separate "burst" email
     flagging that pattern (4.5.2).

The two alert types use separate cooldowns so a burst can still
trigger even if a single-anomaly email just fired.

Configuration via environment variables (SRS Section 9.4):
  EMAIL_USER, EMAIL_PASS  -- SMTP credentials
  SMTP_SERVER, SMTP_PORT  -- SMTP server (defaults to Gmail)
  ALERT_RECIPIENT         -- recipient email (defaults to EMAIL_USER)
"""

import os
import smtplib
import time
from collections import deque
from email.mime.text import MIMEText

SMTP_SERVER = os.environ.get("SMTP_SERVER", "smtp.gmail.com")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
EMAIL_USER = os.environ.get("EMAIL_USER")
EMAIL_PASS = os.environ.get("EMAIL_PASS")
ALERT_RECIPIENT = os.environ.get("ALERT_RECIPIENT", EMAIL_USER)

# --- Per-anomaly alert config ---
PER_ANOMALY_COOLDOWN_SECONDS = 30
_last_per_anomaly_alert_time = 0

# --- Burst threshold alert config ---
BURST_WINDOW_SECONDS = 60       # look at the last 60 seconds
BURST_THRESHOLD = 5             # 5+ anomalies in that window triggers
BURST_COOLDOWN_SECONDS = 300    # don't re-fire burst alert within 5 mins
_recent_anomaly_times = deque()
_last_burst_alert_time = 0


def _send_email(subject: str, body: str):
    """Low-level email send. Returns True on success, False on failure."""
    if not EMAIL_USER or not EMAIL_PASS:
        print("[alerting] EMAIL_USER / EMAIL_PASS not set -- skipping email send.")
        return False

    msg = MIMEText(body)
    msg["Subject"] = subject
    msg["From"] = EMAIL_USER
    msg["To"] = ALERT_RECIPIENT

    try:
        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
            server.starttls()
            server.login(EMAIL_USER, EMAIL_PASS)
            server.sendmail(EMAIL_USER, [ALERT_RECIPIENT], msg.as_string())
        return True
    except Exception as e:
        print(f"[alerting] Failed to send email: {e}")
        return False


def _maybe_send_per_anomaly_alert(result: dict) -> None:
    """One email per anomaly, throttled by PER_ANOMALY_COOLDOWN_SECONDS."""
    global _last_per_anomaly_alert_time
    now = time.time()

    if now - _last_per_anomaly_alert_time < PER_ANOMALY_COOLDOWN_SECONDS:
        remaining = PER_ANOMALY_COOLDOWN_SECONDS - (now - _last_per_anomaly_alert_time)
        print(f"[alerting] Per-anomaly cooldown active ({remaining:.0f}s remaining).")
        return

    subject = f"[Log Anomaly Detected] {result['level']} - score {result['score']:.3f}"
    body = (
        f"An anomaly was detected in the log stream.\n\n"
        f"Timestamp: {result['timestamp']}\n"
        f"Level: {result['level']}\n"
        f"Message: {result['message']}\n"
        f"Anomaly score: {result['score']:.3f} (more negative = more anomalous)\n"
    )

    if _send_email(subject, body):
        print(f"[alerting] Per-anomaly email sent for: {result['message']}")
        _last_per_anomaly_alert_time = now


def _maybe_send_burst_alert() -> None:
    """
    Burst alert: fires when BURST_THRESHOLD anomalies occur within
    BURST_WINDOW_SECONDS. Throttled separately from per-anomaly alerts
    by BURST_COOLDOWN_SECONDS.
    """
    global _last_burst_alert_time
    now = time.time()

    # Drop anomalies older than the window
    while _recent_anomaly_times and now - _recent_anomaly_times[0] > BURST_WINDOW_SECONDS:
        _recent_anomaly_times.popleft()

    count_in_window = len(_recent_anomaly_times)

    if count_in_window < BURST_THRESHOLD:
        return

    if now - _last_burst_alert_time < BURST_COOLDOWN_SECONDS:
        remaining = BURST_COOLDOWN_SECONDS - (now - _last_burst_alert_time)
        print(f"[alerting] Burst cooldown active ({remaining:.0f}s remaining).")
        return

    subject = (
        f"[BURST ALERT] {count_in_window} anomalies in last "
        f"{BURST_WINDOW_SECONDS}s"
    )
    body = (
        f"A burst of anomalies has been detected.\n\n"
        f"Count: {count_in_window} anomalies\n"
        f"Window: last {BURST_WINDOW_SECONDS} seconds\n"
        f"Threshold: {BURST_THRESHOLD}\n\n"
        f"This may indicate a systemic issue rather than an isolated event.\n"
    )

    if _send_email(subject, body):
        print(f"[alerting] BURST email sent -- {count_in_window} anomalies in window.")
        _last_burst_alert_time = now


def send_alert_if_needed(result: dict) -> None:
    """
    Public entry point. Called for every processed log.
    Triggers per-anomaly and/or burst alerts as appropriate.
    """
    if not result.get("is_anomaly"):
        return

    _recent_anomaly_times.append(time.time())
    _maybe_send_per_anomaly_alert(result)
    _maybe_send_burst_alert()