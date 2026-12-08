"""Password hashing, login rate limiting, and session/RBAC helpers."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from collections import defaultdict
from functools import wraps
from typing import Any, Callable

from flask import current_app, g, jsonify, session

from db import get_db

# In-memory sliding window per IP/username key for login throttling.
_login_attempts: dict[str, list[float]] = defaultdict(list)


def hash_password(password: str, salt: str | None = None) -> str:
    """Hash a password with PBKDF2-HMAC-SHA256 and a random 16-byte salt."""
    if salt is None:
        salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        120_000,
    ).hex()
    return f"pbkdf2_sha256${salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2 hash."""
    parts = stored_hash.split("$")
    if len(parts) != 3 or parts[0] != "pbkdf2_sha256":
        return False
    _, salt, expected_digest = parts
    candidate = hash_password(password, salt=salt).split("$")[2]
    return hmac.compare_digest(candidate, expected_digest)


def is_rate_limited(key: str) -> tuple[bool, int]:
    """Check whether login attempts for `key` exceed configured threshold."""
    now = time.monotonic()
    window = current_app.config.get("LOGIN_RATE_LIMIT_WINDOW_SECONDS", 300)
    limit = current_app.config.get("LOGIN_RATE_LIMIT_ATTEMPTS", 8)
    recent = [ts for ts in _login_attempts[key] if now - ts < window]
    _login_attempts[key] = recent
    if len(recent) >= limit:
        retry_after = int(window - (now - recent[0])) + 1
        return True, max(retry_after, 1)
    return False, 0


def record_failed_login(key: str) -> None:
    """Record a failed login timestamp for rate limiting."""
    _login_attempts[key].append(time.monotonic())


def clear_login_attempts(key: str) -> None:
    """Clear recorded failed login attempts after a successful login."""
    _login_attempts.pop(key, None)


def reset_rate_limiter() -> None:
    """Reset all rate-limit buckets (used in automated tests)."""
    _login_attempts.clear()


def load_current_user() -> dict[str, Any] | None:
    """Load the logged-in user row from SQLite into `g.user`, or None."""
    user_id = session.get("user_id")
    if not user_id:
        g.user = None
        return None
    db = get_db()
    row = db.execute(
        "SELECT id, username, display_name, email, role, guardian_xp, created_at "
        "FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()
    if row is None:
        session.pop("user_id", None)
        g.user = None
        return None
    g.user = dict(row)
    return g.user


def login_required(fn: Callable[..., Any]) -> Callable[..., Any]:
    """Require an authenticated user session for JSON API endpoints."""

    @wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        if g.get("user") is None:
            return jsonify({"error": "Authentication required."}), 401
        return fn(*args, **kwargs)

    return wrapper


def admin_required(fn: Callable[..., Any]) -> Callable[..., Any]:
    """Require an authenticated administrator session."""

    @wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        user = g.get("user")
        if user is None:
            return jsonify({"error": "Authentication required."}), 401
        if user.get("role") != "admin":
            return jsonify({"error": "Administrator privileges required."}), 403
        return fn(*args, **kwargs)

    return wrapper
