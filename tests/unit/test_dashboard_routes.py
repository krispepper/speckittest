from datetime import datetime, timedelta, timezone

from app.messages import message_text
from app.models import ADMINISTRATOR, DEVELOPER, PROJECT_LEAD


def test_anonymous_is_redirected_to_login(client):
    response = client.get("/")
    assert response.status_code == 302 and response.headers["Location"].endswith("/login")


def test_landing_page_shows_name_and_logout(client, make_user, login_as):
    login_as(client, make_user(email="sam@example.edu", display_name="Sam Developer"))
    response = client.get("/")
    assert response.status_code == 200
    assert b"Sam Developer" in response.data
    assert b'action="/logout"' in response.data


def test_expired_session_redirects_with_message(client, make_user, login_as):
    login_as(client, make_user(), login_at=datetime.now(timezone.utc) - timedelta(days=7, seconds=1))
    response = client.get("/", follow_redirects=True)
    assert message_text("session_expired").encode() in response.data.replace(b"&#39;", b"'")


def test_single_role(client, make_user, login_as):
    login_as(client, make_user(roles=(DEVELOPER,)))
    page = client.get("/").data
    assert b"<li>Developer</li>" in page
    assert b"Project Lead" not in page
    assert b"Administrator" not in page


def test_multiple_roles_all_shown(client, make_user, login_as):
    login_as(client, make_user(roles=(DEVELOPER, PROJECT_LEAD)))
    page = client.get("/").data
    assert b"<li>Developer</li>" in page and b"<li>Project Lead</li>" in page
    assert b"Grant Project Lead" in page


def test_all_three_roles_shown(client, make_user, login_as):
    login_as(client, make_user(roles=(ADMINISTRATOR, DEVELOPER, PROJECT_LEAD)))
    page = client.get("/").data
    for label in (b"Developer", b"Project Lead", b"Administrator"):
        assert b"<li>" + label + b"</li>" in page


def test_duplicate_roles_shown_once(client, make_user, login_as):
    login_as(client, make_user(roles=(DEVELOPER,)), roles=[DEVELOPER, DEVELOPER])
    with client.session_transaction() as sess:
        sess["role_labels"] = ["Developer", "Developer"]
    page = client.get("/").data
    assert page.count(b"<li>Developer</li>") == 1


def test_grant_link_only_for_project_leads(client, make_user, login_as):
    login_as(client, make_user(roles=(DEVELOPER,)))
    assert b"Grant Project Lead" not in client.get("/").data


def test_grant_link_hidden_for_administrator_without_lead(client, make_user, login_as):
    login_as(client, make_user(roles=(ADMINISTRATOR, DEVELOPER)))
    page = client.get("/").data
    assert b"<li>Administrator</li>" in page
    assert b"Grant Project Lead" not in page


# --- 002 Create Project ------------------------------------------------------------------------

CREATE_LINK = 'href="/projects/new"'


def _home(client):
    return client.get("/").get_data(as_text=True).replace("&#39;", "'")


def test_project_lead_sees_create_project_link(client, make_user, login_as):
    login_as(client, make_user(roles=(DEVELOPER, PROJECT_LEAD)))
    page = _home(client)
    assert CREATE_LINK in page and "Create project" in page
