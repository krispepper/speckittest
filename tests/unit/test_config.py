from datetime import timedelta

import pytest
from sqlalchemy.pool import NullPool

from app import create_app
from app.config import ConfigError, load_config, normalize_database_url

VALID_ENV = {
    "SECRET_KEY": "s3cret",
    "DATABASE_URL": "sqlite://",
    "GOOGLE_CLIENT_ID": "id",
    "GOOGLE_CLIENT_SECRET": "secret",
}


@pytest.mark.parametrize("missing", ["SECRET_KEY", "DATABASE_URL", "GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET"])
def test_missing_required_variable_is_named(missing):
    env = {k: v for k, v in VALID_ENV.items() if k != missing}
    with pytest.raises(ConfigError, match=missing):
        load_config(env)


def test_blank_required_variable_counts_as_missing():
    with pytest.raises(ConfigError, match="SECRET_KEY"):
        load_config({**VALID_ENV, "SECRET_KEY": "   "})


def test_defaults():
    config = load_config(VALID_ENV)
    assert config["PROJECT_LEAD_EMAILS"] == ""
    assert config["ADMIN_EMAILS"] == ""
    assert config["SESSION_COOKIE_SECURE"] is True
    assert config["SESSION_COOKIE_HTTPONLY"] is True
    assert config["SESSION_COOKIE_SAMESITE"] == "Lax"
    assert config["PERMANENT_SESSION_LIFETIME"] == timedelta(days=7)
    assert config["SESSION_REFRESH_EACH_REQUEST"] is False
    assert config["WTF_CSRF_TIME_LIMIT"] is None  # CSRF tokens last as long as the session
    assert config["LOG_LEVEL"] == "INFO"
    assert config["SQLALCHEMY_ENGINE_OPTIONS"] == {}


def test_cookie_secure_can_be_disabled_for_local_http():
    assert load_config({**VALID_ENV, "SESSION_COOKIE_SECURE": "false"})["SESSION_COOKIE_SECURE"] is False


def test_postgres_url_gets_serverless_pool_options():
    config = load_config({**VALID_ENV, "DATABASE_URL": "postgresql://u:p@host:6543/postgres"})
    assert config["SQLALCHEMY_DATABASE_URI"].startswith("postgresql+psycopg://")
    assert config["SQLALCHEMY_ENGINE_OPTIONS"]["poolclass"] is NullPool
    assert config["SQLALCHEMY_ENGINE_OPTIONS"]["connect_args"] == {"prepare_threshold": None}


@pytest.mark.parametrize(
    "url,expected",
    [
        ("postgres://u@h/db", "postgresql+psycopg://u@h/db"),
        ("postgresql://u@h/db", "postgresql+psycopg://u@h/db"),
        ("postgresql+psycopg://u@h/db", "postgresql+psycopg://u@h/db"),
        ("sqlite://", "sqlite://"),
    ],
)
def test_normalize_database_url(url, expected):
    assert normalize_database_url(url) == expected


def test_create_app_from_environment(monkeypatch):
    for key, value in VALID_ENV.items():
        monkeypatch.setenv(key, value)
    app = create_app()
    assert app.config["SECRET_KEY"] == "s3cret"


def test_create_app_refuses_to_start_without_config(monkeypatch):
    for key in VALID_ENV:
        monkeypatch.delenv(key, raising=False)
    with pytest.raises(ConfigError):
        create_app()


EMAIL_SETTINGS = {
    "INVITE_EMAIL_ADDRESS": "board@example.com",
    "INVITE_GOOGLE_CLIENT_ID": "invite-id",
    "INVITE_GOOGLE_CLIENT_SECRET": "invite-secret",
    "INVITE_GOOGLE_REFRESH_TOKEN": "invite-token",
    "APP_BASE_URL": "https://board.example.com",
}


def test_email_settings_are_trimmed():
    config = load_config({**VALID_ENV, **{name: f" {value} " for name, value in EMAIL_SETTINGS.items()}})
    assert {name: config[name] for name in EMAIL_SETTINGS} == EMAIL_SETTINGS
    assert load_config({**VALID_ENV, "APP_BASE_URL": "https://x.example/"})["APP_BASE_URL"] == "https://x.example"


@pytest.mark.parametrize("missing", [*EMAIL_SETTINGS, None])
def test_app_starts_without_email_settings(missing):
    given = {name: value for name, value in EMAIL_SETTINGS.items() if missing and name != missing}
    config = load_config({**VALID_ENV, **given})
    assert config[missing or "APP_BASE_URL"] == ""
