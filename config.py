"""Application configuration for GreenRoots Community Tree Portal."""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


class Config:
    """Default Flask configuration backed by environment variables."""

    SECRET_KEY: str = os.environ.get("GREENROOTS_SECRET_KEY") or os.urandom(32).hex()
    DATABASE_PATH: str = os.environ.get(
        "GREENROOTS_DB_PATH", str(BASE_DIR / "greenroots.db")
    )
    UPLOAD_FOLDER: str = os.environ.get(
        "GREENROOTS_UPLOAD_DIR", str(BASE_DIR / "static" / "uploads")
    )
    MAX_CONTENT_LENGTH: int = 5 * 1024 * 1024  # 5 MB max upload
    SESSION_COOKIE_HTTPONLY: bool = True
    SESSION_COOKIE_SAMESITE: str = "Lax"
    SESSION_COOKIE_SECURE: bool = os.environ.get("GREENROOTS_COOKIE_SECURE", "0") == "1"
    GEMINI_API_KEY: str = os.environ.get("GEMINI_API_KEY", "").strip()
    LOGIN_RATE_LIMIT_ATTEMPTS: int = 8
    LOGIN_RATE_LIMIT_WINDOW_SECONDS: int = 300
