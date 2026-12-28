"""CSRF handling shared by every form (002 research R4), checked on the existing grant form."""

import re
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from freezegun import freeze_time

from app.extensions import db
from app.messages import message_text
from app.models import DEVELOPER, PROJECT_LEAD, InvitationEmail, ProjectInvitation, ProjectMember, Story


@pytest.fixture
def csrf_client(csrf_app):
    return csrf_app.test_client()


@pytest.fixture
def lead(make_user):
    return make_user(email="lead@example.edu", roles=(DEVELOPER, PROJECT_LEAD))


def _token(client):
    page = client.get("/roles/grant").get_data(as_text=True)
    return re.search(r'name="csrf_token" value="([^"]+)"', page).group(1)


def _submit(client, token=None):
    data = {"email": "not-an-email"}
    if token:
        data["csrf_token"] = token
    return client.post("/roles/grant", data=data)


def _assert_sent_to_login_as_expired(client, response):
    assert response.status_code == 302 and response.headers["Location"].endswith("/login")
    with client.session_transaction() as sess:
        assert "user_id" not in sess
    assert message_text("session_expired") in client.get("/login").get_data(as_text=True)


def test_form_open_for_two_hours_is_accepted(csrf_client, lead, login_as):
    login_as(csrf_client, lead)
    token = _token(csrf_client)
    with freeze_time(datetime.now(timezone.utc) + timedelta(hours=2)):
        response = _submit(csrf_client, token)
    assert response.status_code == 200
    assert message_text("grant_invalid_email") in response.get_data(as_text=True)


def test_post_without_a_session_goes_to_login(csrf_client):
    _assert_sent_to_login_as_expired(csrf_client, _submit(csrf_client))


def test_post_after_login_expired_without_token_goes_to_login(csrf_client, lead, login_as):
    login_as(csrf_client, lead, login_at=datetime.now(timezone.utc) - timedelta(days=7, seconds=1))
    _assert_sent_to_login_as_expired(csrf_client, _submit(csrf_client))


def test_post_after_login_expired_with_valid_token_goes_to_login(csrf_client, lead, login_as):
    login_as(csrf_client, lead, login_at=datetime.now(timezone.utc) - timedelta(days=6, hours=23))
    token = _token(csrf_client)
    with freeze_time(datetime.now(timezone.utc) + timedelta(hours=2)):
        response = _submit(csrf_client, token)
        _assert_sent_to_login_as_expired(csrf_client, response)


def test_valid_session_without_token_is_still_rejected(csrf_client, lead, login_as):
    login_as(csrf_client, lead)
    assert _submit(csrf_client).status_code == 400


def test_valid_session_with_forged_token_is_still_rejected(csrf_client, lead, login_as):
    login_as(csrf_client, lead)
    _token(csrf_client)
    assert _submit(csrf_client, "forged").status_code == 400


# --- 003 Add Stories: the story form -----------------------------------------------------------

def _submit_story(client, project):
    data = {"title": "Log in", "form_token": str(uuid.uuid4())}
    return client.post(f"/projects/{project.id}/stories", data=data)


@pytest.mark.parametrize("login_age", [None, timedelta(days=7, seconds=1)], ids=["no session", "expired"])
def test_story_form_without_a_valid_session_goes_to_login(csrf_client, lead, make_project, login_as, login_age):
    project = make_project(lead)
    if login_age:
        login_as(csrf_client, lead, login_at=datetime.now(timezone.utc) - login_age)
    _assert_sent_to_login_as_expired(csrf_client, _submit_story(csrf_client, project))
    assert db.session.query(Story).count() == 0


def test_story_form_without_csrf_token_is_rejected(csrf_client, lead, make_project, login_as):
    login_as(csrf_client, lead)
    assert _submit_story(csrf_client, make_project(lead)).status_code == 400
    assert db.session.query(Story).count() == 0


# --- 004 Email Invites: every people route -----------------------------------------------------

@pytest.fixture
def people_paths(lead, make_user, make_project, make_member, make_invitation):
    project, sam = make_project(lead), make_user(email="sam@example.edu")
    make_member(project, sam)
    invitation = make_invitation(project, "new@example.edu")
    return [
        f"/projects/{project.id}/{path}"
        for path in ("invitations", f"invitations/{invitation.id}/send",
                     f"invitations/{invitation.id}/cancel", f"developers/{sam.id}/remove")
    ]


def _people_unchanged():
    counts = [db.session.query(model).count() for model in (ProjectMember, ProjectInvitation, InvitationEmail)]
    return counts == [1, 1, 0]


@pytest.mark.parametrize("login_age", [None, timedelta(days=7, seconds=1)], ids=["no session", "expired"])
def test_people_routes_without_a_valid_session_go_to_login(csrf_client, lead, people_paths, login_as, login_age):
    for path in people_paths:
        if login_age:
            login_as(csrf_client, lead, login_at=datetime.now(timezone.utc) - login_age)
        _assert_sent_to_login_as_expired(csrf_client, csrf_client.post(path, data={"email": "x@example.edu"}))
    assert _people_unchanged()


def test_people_routes_without_csrf_token_are_rejected(csrf_client, lead, people_paths, login_as):
    login_as(csrf_client, lead)
    for path in people_paths:
        assert csrf_client.post(path, data={"email": "x@example.edu"}).status_code == 400
    assert _people_unchanged()
