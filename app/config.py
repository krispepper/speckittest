"""Application configuration loaded from environment variables.

See specs/001-user-login/contracts/environment.md and research R3/R4/R11.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from datetime import timedelta

from sqlalchemy.pool import NullPool

REQUIRED_VARIABLES = (
    "SECRET_KEY",
    "DATABASE_URL",
    "GOOGLE_CLIENT_ID",
    "GOOGLE_CLIENT_SECRET",
)

# Needed to email invitations. Without them the app still runs and reports emails as not sent
# (specs/004-email-invites/contracts/email.md).
EMAIL_VARIABLES = (
    "INVITE_EMAIL_ADDRESS",
    "INVITE_GOOGLE_CLIENT_ID",
    "INVITE_GOOGLE_CLIENT_SECRET",
    "INVITE_GOOGLE_REFRESH_TOKEN",
    "APP_BASE_URL",
)

SESSION_LIFETIME = timedelta(days=7)


class ConfigError(RuntimeError):
    """Raised when required configuration is missing or invalid."""


def _as_bool(value: str | None, default: bool) -> bool:
    if value is None or value.strip() == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def normalize_database_url(url: str) -> str:
    """Make Postgres URLs use the psycopg (v3) driver.

    Supabase hands out ``postgresql://`` / ``postgres://`` URLs, which SQLAlchemy would map to
    psycopg2 (not installed).
    """
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


def engine_options_for(url: str) -> dict:
    """Serverless-safe engine options for Postgres behind the Supavisor pooler (R4)."""
    if url.startswith("postgresql"):
        return {"poolclass": NullPool, "connect_args": {"prepare_threshold": None}}
    return {}


def session_settings(secure: bool) -> dict:
    """Session cookie settings (R3). The fixed 7-day limit is also enforced server-side."""
    return {
        "PERMANENT_SESSION_LIFETIME": SESSION_LIFETIME,
        "SESSION_REFRESH_EACH_REQUEST": False,
        "SESSION_COOKIE_SECURE": secure,
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
    }


def load_config(environ: Mapping[str, str] | None = None) -> dict:
    """Read and validate configuration from the environment."""
    env = os.environ if environ is None else environ
    missing = [name for name in REQUIRED_VARIABLES if not (env.get(name) or "").strip()]
    if missing:
        raise ConfigError(
            "Missing required environment variable(s): " + ", ".join(missing)
            + ". See specs/001-user-login/contracts/environment.md."
        )

    database_url = normalize_database_url(env["DATABASE_URL"].strip())
    config = {
        "SECRET_KEY": env["SECRET_KEY"].strip(),
        "SQLALCHEMY_DATABASE_URI": database_url,
        "SQLALCHEMY_ENGINE_OPTIONS": engine_options_for(database_url),
        "GOOGLE_CLIENT_ID": env["GOOGLE_CLIENT_ID"].strip(),
        "GOOGLE_CLIENT_SECRET": env["GOOGLE_CLIENT_SECRET"].strip(),
        "PROJECT_LEAD_EMAILS": env.get("PROJECT_LEAD_EMAILS", ""),
        "ADMIN_EMAILS": env.get("ADMIN_EMAILS", ""),
        "WTF_CSRF_TIME_LIMIT": None,  # tokens last as long as the session (002 research R4)
        "LOG_LEVEL": (env.get("LOG_LEVEL") or "INFO").strip().upper(),
    }
    config.update({name: (env.get(name) or "").strip() for name in EMAIL_VARIABLES})
    config["APP_BASE_URL"] = config["APP_BASE_URL"].rstrip("/")
    config.update(session_settings(_as_bool(env.get("SESSION_COOKIE_SECURE"), True)))
    return config


class TestConfig:
    """Configuration for unit tests: in-memory SQLite, dummy secrets, CSRF off by default."""

    __test__ = False  # not a pytest test class

    TESTING = True
    SECRET_KEY = "test-secret-key"
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    SQLALCHEMY_ENGINE_OPTIONS: dict = {}
    GOOGLE_CLIENT_ID = "test-client-id"
    GOOGLE_CLIENT_SECRET = "test-client-secret"
    PROJECT_LEAD_EMAILS = ""
    ADMIN_EMAILS = ""
    INVITE_EMAIL_ADDRESS = ""
    INVITE_GOOGLE_CLIENT_ID = ""
    INVITE_GOOGLE_CLIENT_SECRET = ""
    INVITE_GOOGLE_REFRESH_TOKEN = ""
    APP_BASE_URL = ""
    LOG_LEVEL = "DEBUG"
    WTF_CSRF_ENABLED = False
    WTF_CSRF_TIME_LIMIT = None
    SERVER_NAME = "localhost"
    PERMANENT_SESSION_LIFETIME = SESSION_LIFETIME
    SESSION_REFRESH_EACH_REQUEST = False
    SESSION_COOKIE_SECURE = False
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
