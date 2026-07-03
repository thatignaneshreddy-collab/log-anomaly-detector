"""
auth.py

Password hashing and session-token primitives.

Uses SHA-256 with a per-user random salt for password hashing.
This is the standard "defensible textbook" approach; production
systems typically use bcrypt or argon2 (which are deliberately
slow to resist brute force). That's documented as future work.

Session tokens are 32-char URL-safe random strings generated
via secrets.token_urlsafe, and validated against the sessions
table in auth_storage on every protected request.
"""

import hashlib
import secrets


def generate_salt() -> str:
    """Returns a 16-byte random salt as a hex string (32 chars)."""
    return secrets.token_hex(16)


def hash_password(password: str, salt: str) -> str:
    """
    Hashes a password with the given salt using SHA-256.
    Returns a hex-encoded digest.

    The salt is prepended to the password before hashing, which
    means two users with the SAME password get different hashes
    (defeating rainbow-table attacks).
    """
    combined = (salt + password).encode("utf-8")
    return hashlib.sha256(combined).hexdigest()


def verify_password(password: str, salt: str, expected_hash: str) -> bool:
    """
    Verifies a plaintext password against a stored salt + hash.
    Uses secrets.compare_digest for constant-time comparison,
    which prevents timing attacks where an attacker measures how
    long the comparison takes to infer which characters match.
    """
    candidate_hash = hash_password(password, salt)
    return secrets.compare_digest(candidate_hash, expected_hash)


def generate_session_token() -> str:
    """
    Returns a 32-character URL-safe random token. Uses the
    'secrets' module (cryptographically strong RNG), not
    the 'random' module (which is not safe for security use).
    """
    return secrets.token_urlsafe(32)