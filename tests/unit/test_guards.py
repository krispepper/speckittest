from datetime import datetime, timedelta, timezone

import pytest
from flask import Flask

from app.guards import login_required, role_required
from app.messages import message_text
from app.models import ADMINISTRATOR, DEVELOPER, PROJECT_LEAD


@pytest.fixture
def guarded_client(app):
    @app.get("/_guarded")
    @login_required
    def guarded():
        return "ok"

    @app.get("/_lead_only")
    @login_required
    @role_required(PROJECT_LEAD)
    def lead_only():
        return "lead"

    return app.test_client()


def session_of(client):
    with client.session_transaction() as sess:
        return dict(sess)


def test_valid_session_passes(guarded_client, make_user, login_as):
    login_as(guarded_client, make_user())
    assert guarded_client.get("/_guarded").data == b"ok"


@pytest.mark.parametrize("breakage", ["empty_roles", "missing_login_at"])
def test_invalid_session_is_cleared(guarded_client, make_user, login_as, breakage):
    login_as(guarded_client, make_user())
    with guarded_client.session_transaction() as sess:
        if breakage == "empty_roles":
            sess["roles"] = []
            sess["role_labels"] = []
        else:
            del sess["login_at"]
    response = guarded_client.get("/_guarded")
    assert response.status_code == 302 and response.headers["Location"].endswith("/login")
    assert "user_id" not in session_of(guarded_client)


def test_expired_session_flashes(guarded_client, make_user, login_as):
    login_as(guarded_client, make_user(), login_at=datetime.now(timezone.utc) - timedelta(days=8))
    guarded_client.get("/_guarded")
    sess = session_of(guarded_client)
    assert "user_id" not in sess
    assert [m for _, m in sess["_flashes"]] == [message_text("session_expired")]


def test_role_required(guarded_client, make_user, login_as):
    login_as(guarded_client, make_user(email="s@example.edu", roles=(DEVELOPER,)))
    assert guarded_client.get("/_lead_only").status_code == 403
    login_as(guarded_client, make_user(email="a@example.edu", roles=(ADMINISTRATOR, DEVELOPER)))
    assert guarded_client.get("/_lead_only").status_code == 403
    login_as(guarded_client, make_user(email="l@example.edu", roles=(DEVELOPER, PROJECT_LEAD)))
    assert guarded_client.get("/_lead_only").data == b"lead"


def test_only_the_project_page_is_remembered(app, guarded_client):
    guarded_client.get("/_guarded")
    assert "next_project_id" not in session_of(guarded_client)
    guarded_client.get("/projects/7")
    assert session_of(guarded_client)["next_project_id"] == 7
