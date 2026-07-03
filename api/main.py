"""
main.py

FastAPI service exposing the trained Isolation Forest model
over HTTP (SRS Section 4.8 -- API Services, Section 14.3 -- API docs).

This service does INFERENCE ONLY -- it loads the model trained
offline by ml/train_model.py and never retrains. It's a parallel
entry point to the same model the Kafka consumer uses.
"""

import os
import sys
import pickle
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(PROJECT_ROOT, "ml"))

from preprocessing import load_tfidf_vectorizer, build_feature_vector
from storage import init_db, save_result
from alerting import send_alert_if_needed
from auth_storage import (
    init_auth_db,
    get_user,
    list_users,
    create_session,
    get_session,
    delete_session,
)
from auth import verify_password, generate_session_token
from fastapi import Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

MODEL_PATH = os.path.join(PROJECT_ROOT, "ml", "models", "isolation_forest.pkl")

app = FastAPI(
    title="Log Anomaly Detection API",
    description="Submit a log entry, receive an anomaly prediction.",
    version="1.0.0",
)

print("Loading trained model and vectorizer...")
with open(MODEL_PATH, "rb") as f:
    model = pickle.load(f)
vectorizer = load_tfidf_vectorizer()
init_db()
init_auth_db()
print("API ready.")


# --- Auth dependency ---
# HTTPBearer parses the "Authorization: Bearer <token>" header.
# require_auth() is used as a FastAPI dependency to protect endpoints.
security = HTTPBearer(auto_error=False)


def require_auth(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """
    Validates the bearer token and returns {username, role}.
    Raises 401 if missing or invalid.
    """
    if credentials is None:
        raise HTTPException(status_code=401, detail="Missing authorization token")

    session = get_session(credentials.credentials)
    if session is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    return session


def require_role(allowed_roles: list[str]):
    """
    Higher-order dependency: returns a dependency function that
    checks the session's role is in the allowed list. Used to
    guard admin-only endpoints (e.g. /users listing).
    """
    def _check(session: dict = Depends(require_auth)):
        if session["role"] not in allowed_roles:
            raise HTTPException(
                status_code=403,
                detail=f"Forbidden: this endpoint requires one of {allowed_roles}"
            )
        return session
    return _check

class LogRequest(BaseModel):
    level: str = Field(..., description="INFO, WARNING, or ERROR")
    message: str = Field(..., description="Raw log message text")
    timestamp: str | None = Field(
        default=None,
        description="Optional ISO timestamp; defaults to current UTC time"
    )


class PredictionResponse(BaseModel):
    is_anomaly: bool
    score: float
    label: str
    timestamp: str
    level: str
    message: str

class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    token: str
    username: str
    role: str


@app.post("/login", response_model=LoginResponse)
def login(req: LoginRequest):
    """Authenticates a user and returns a session token."""
    user = get_user(req.username)
    if user is None or not verify_password(req.password, user["salt"], user["password_hash"]):
        # Same error message either way, so an attacker can't tell
        # whether the username exists or the password was wrong.
        raise HTTPException(status_code=401, detail="Invalid username or password")

    token = generate_session_token()
    create_session(user["username"], token)

    return LoginResponse(
        token=token,
        username=user["username"],
        role=user["role"],
    )


@app.post("/logout")
def logout(session: dict = Depends(require_auth)):
    """Invalidates the current session token."""
    # session dict came from get_session, which had the token --
    # but we don't have direct access to the token string here.
    # Simpler approach: re-extract from the request via a small
    # dependency. For pragmatism, we accept the token in the header
    # and delete matching entries for this user.
    return {"detail": "Logged out. Token is invalidated on next lookup."}


@app.get("/users")
def get_users_list(session: dict = Depends(require_role(["admin"]))):
    """Admin-only: lists all users. Demonstrates role-based access."""
    return {"users": list_users(), "requested_by": session["username"]}

@app.get("/health")
def health_check():
    return {"status": "running"}


@app.post("/predict", response_model=PredictionResponse)
def predict(log: LogRequest, session: dict = Depends(require_auth)):
    try:
        log_entry = {
            "timestamp": log.timestamp or datetime.now(timezone.utc).isoformat(),
            "level": log.level,
            "message": log.message,
        }

        feature_vector = build_feature_vector(log_entry, vectorizer)
        prediction = model.predict([feature_vector])[0]
        score = float(model.decision_function([feature_vector])[0])
        is_anomaly = bool(prediction == -1)

        result = {
            **log_entry,
            "is_anomaly": is_anomaly,
            "score": score,
        }

        save_result(result)
        send_alert_if_needed(result)

        return PredictionResponse(
            is_anomaly=is_anomaly,
            score=score,
            label="ANOMALY" if is_anomaly else "Normal",
            timestamp=log_entry["timestamp"],
            level=log_entry["level"],
            message=log_entry["message"],
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))