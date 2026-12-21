from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from flask import session

from app.services.session_service import (
    SessionStatus,
    current_display_name,
    current_role_labels,
    current_roles,
    current_user_id,
    end_session,
    start_session,
    validate_session,
)

NOW = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)
USER = SimpleNamespace(id=7, display_name="Sam")
DEV_ROLE = SimpleNamespace(name="dev", display_label="Developer")
LEAD_ROLE = SimpleNamespace(name="lead", display_label="Project Lead")
ADMIN_ROLE = SimpleNamespace(name="admin", display_label="Administrator")


def test_start_session_sorts_and_dedupes(app):
    with app.test_request_context():
        session["stale"] = "x"
        start_session(USER, [LEAD_ROLE, DEV_ROLE, ADMIN_ROLE, LEAD_ROLE], now=NOW)
        assert "stale" not in session
        assert session["roles"] == ["admin", "dev", "lead"]
        assert session["role_labels"] == ["Administrator", "Developer", "Project Lead"]
        assert session["login_at"] == int(NOW.timestamp())
        assert session.permanent is True
        assert current_user_id() == 7 and current_display_name() == "Sam"
        assert current_roles() == ["admin", "dev", "lead"]


def test_validate_session_lifetime(app):
    with app.test_request_context():
        start_session(USER, [DEV_ROLE], now=NOW)
        assert validate_session(NOW + timedelta(days=7) - timedelta(seconds=1)) is SessionStatus.VALID
        assert validate_session(NOW + timedelta(days=7)) is SessionStatus.EXPIRED


def test_validate_session_anonymous_and_invalid(app):
    with app.test_request_context():
        assert validate_session(NOW) is SessionStatus.ANONYMOUS
        start_session(USER, [DEV_ROLE], now=NOW)
        session["roles"] = []
        assert validate_session(NOW) is SessionStatus.INVALID
        start_session(USER, [DEV_ROLE], now=NOW)
        del session["login_at"]
        assert validate_session(NOW) is SessionStatus.INVALID
        start_session(USER, [DEV_ROLE], now=NOW)
        session["role_labels"] = []
        assert validate_session(NOW) is SessionStatus.INVALID


def test_validate_session_defaults_to_current_time(app):
    with app.test_request_context():
        start_session(USER, [DEV_ROLE])
        assert validate_session() is SessionStatus.VALID


def test_role_labels_deduplicated(app):
    with app.test_request_context():
        session["role_labels"] = ["Developer", "Developer", "Project Lead"]
        assert current_role_labels() == ["Developer", "Project Lead"]


def test_end_session_clears_everything(app):
    with app.test_request_context():
        start_session(USER, [DEV_ROLE], now=NOW)
        end_session()
        assert dict(session) == {}
