import re
from datetime import datetime, timedelta, timezone

import pytest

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


LEAD_EMPTY = "You don't have any projects yet."


def test_projects_are_listed_newest_first(client, make_user, make_project, login_as):
    lead = make_user(roles=(DEVELOPER, PROJECT_LEAD))
    now = datetime(2026, 12, 28, tzinfo=timezone.utc)
    old = make_project(lead, "Old", created_at=now)
    new = make_project(lead, "New", created_at=now + timedelta(hours=1))
    make_project(make_user(email="other@example.edu"), "Someone else's")
    login_as(client, lead)
    page = _home(client)
    assert re.findall(r'<a href="/projects/(\d+)">([^<]+)</a>', page) == [(str(new.id), "New"), (str(old.id), "Old")]
    assert CREATE_LINK in page and LEAD_EMPTY not in page
    assert "Someone else's" not in page


def test_project_lead_without_projects(client, make_user, login_as):
    login_as(client, make_user(roles=(DEVELOPER, PROJECT_LEAD)))
    page = _home(client)
    assert LEAD_EMPTY in page and CREATE_LINK in page


def test_owner_without_lead_sees_projects_but_no_create_link(client, make_user, make_project, login_as):
    former_lead = make_user(roles=(DEVELOPER,))
    make_project(former_lead, "Still mine")
    login_as(client, former_lead)
    page = _home(client)
    assert "Still mine" in page and CREATE_LINK not in page


def test_project_names_are_escaped(client, make_user, make_project, login_as):
    lead = make_user(roles=(DEVELOPER, PROJECT_LEAD))
    make_project(lead, "<b>Bold</b>")
    login_as(client, lead)
    page = _home(client)
    assert "&lt;b&gt;Bold&lt;/b&gt;" in page and "<b>Bold" not in page


def test_created_project_is_listed_after_logging_out_and_in(client, make_user, login_as):
    lead = make_user(roles=(DEVELOPER, PROJECT_LEAD))
    login_as(client, lead)
    client.post("/projects", data={"name": "Keeps", "sprint_length_weeks": "2"})
    assert ">Keeps</a>" in _home(client)
    client.post("/logout")
    assert client.get("/").status_code == 302
    login_as(client, lead)
    assert ">Keeps</a>" in _home(client)


@pytest.mark.parametrize("roles", [(DEVELOPER,), (ADMINISTRATOR, DEVELOPER)])
def test_users_without_lead_or_projects(client, make_user, login_as, roles):
    login_as(client, make_user(roles=roles))
    page = _home(client)
    assert "You're not on any projects yet." in page
    assert CREATE_LINK not in page and LEAD_EMPTY not in page


def test_page_title_covers_more_than_roles(client, make_user, login_as):
    login_as(client, make_user())
    assert "<title>Home · Sprint Board</title>" in _home(client)


# --- 004 Email Invites -------------------------------------------------------------------------

def test_joined_projects_are_listed(client, make_user, make_project, make_member, login_as):
    owner, sam = make_user(email="lead@example.edu"), make_user(email="sam@example.edu")
    project = make_project(owner, "Joined")
    make_project(owner, "Not joined")
    make_member(project, sam)
    login_as(client, sam)
    page = _home(client)
    assert f'<a href="/projects/{project.id}">Joined</a>' in page and "Not joined" not in page
    assert "You're not on any projects yet." not in page and CREATE_LINK not in page


def test_project_lead_who_only_joined_projects(client, make_user, make_project, make_member, login_as):
    lead = make_user(email="lead2@example.edu", roles=(DEVELOPER, PROJECT_LEAD))
    make_member(make_project(make_user(), "Joined"), lead)
    login_as(client, lead)
    page = _home(client)
    assert ">Joined</a>" in page and CREATE_LINK in page and LEAD_EMPTY not in page


# --- 005 UI Pass -------------------------------------------------------------------------------

@pytest.mark.parametrize("roles,main_actions", [((DEVELOPER, PROJECT_LEAD), 1), ((DEVELOPER,), 0)])
def test_landing_page_layout(client, make_user, make_project, login_as, roles, main_actions):
    user = make_user(roles=roles)
    make_project(user)
    login_as(client, user)
    page = _home(client)
    assert re.findall(r"<h2>(.*?)</h2>", page) == ["Your projects", "Your roles"]
    assert page.count('main-action"') == main_actions == page.count('main-action" ' + CREATE_LINK)
    assert page.count('action="/logout"') == 1
