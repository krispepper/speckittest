from datetime import datetime, timedelta, timezone

from app.messages import message_text
from app.models import PROJECT_LEAD, STUDENT


def test_anonymous_is_redirected_to_login(client):
    response = client.get("/")
    assert response.status_code == 302 and response.headers["Location"].endswith("/login")


def test_landing_page_shows_name_and_logout(client, make_user, login_as):
    login_as(client, make_user(email="sam@example.edu", display_name="Sam Student"))
    response = client.get("/")
    assert response.status_code == 200
    assert b"Sam Student" in response.data
    assert b'action="/logout"' in response.data


def test_expired_session_redirects_with_message(client, make_user, login_as):
    login_as(client, make_user(), login_at=datetime.now(timezone.utc) - timedelta(days=7, seconds=1))
    response = client.get("/", follow_redirects=True)
    assert message_text("session_expired").encode() in response.data.replace(b"&#39;", b"'")


def test_single_role(client, make_user, login_as):
    login_as(client, make_user(roles=(STUDENT,)))
    page = client.get("/").data
    assert b"<li>Student</li>" in page
    assert b"Project Lead" not in page


def test_multiple_roles_all_shown(client, make_user, login_as):
    login_as(client, make_user(roles=(STUDENT, PROJECT_LEAD)))
    page = client.get("/").data
    assert b"<li>Student</li>" in page and b"<li>Project Lead</li>" in page
    assert b"Grant Project Lead" in page


def test_duplicate_roles_shown_once(client, make_user, login_as):
    login_as(client, make_user(roles=(STUDENT,)), roles=[STUDENT, STUDENT])
    with client.session_transaction() as sess:
        sess["role_labels"] = ["Student", "Student"]
    page = client.get("/").data
    assert page.count(b"<li>Student</li>") == 1


def test_grant_link_only_for_project_leads(client, make_user, login_as):
    login_as(client, make_user(roles=(STUDENT,)))
    assert b"Grant Project Lead" not in client.get("/").data
