import logging
import re
from datetime import datetime, timedelta, timezone

import pytest

from app.extensions import db
from app.messages import message_text
from app.models import RoleAssignment, User
from app.services.auth_service import LoginResult, LoginStatus
from tests.conftest import FAKE_ACCESS_TOKEN, FAKE_ID_TOKEN, FakeGoogle, same_page

SESSION_KEYS = {"user_id", "display_name", "roles", "role_labels", "login_at"}


def session_of(client):
    with client.session_transaction() as sess:
        return dict(sess)


def flashed(client):
    return [m for _, m in session_of(client).get("_flashes", [])]


def callback(client, **params):
    query = "&".join(f"{k}={v}" for k, v in (params or {"code": "c", "state": "s"}).items())
    return client.get(f"/auth/callback?{query}")


# --- US1 ---------------------------------------------------------------------------------------

def test_login_page_renders(client):
    response = client.get("/login")
    assert response.status_code == 200
    assert b"Sign in with Google" in response.data


def test_login_page_redirects_when_logged_in(client, make_user, login_as):
    login_as(client, make_user())
    response = client.get("/login")
    assert response.status_code == 302 and response.headers["Location"].endswith("/")


def test_login_google_redirects_to_google(client, fake_google):
    response = client.get("/login/google")
    assert response.status_code == 302
    assert response.headers["Location"].startswith("https://accounts.google.com/")
    assert fake_google.redirect_uri.endswith("/auth/callback")


def test_login_google_when_google_unreachable(client, fake_google):
    fake_google.redirect_error = ConnectionError("discovery failed")
    response = client.get("/login/google")
    assert response.status_code == 302 and response.headers["Location"].endswith("/login")
    assert flashed(client) == [message_text("login_failed")]
    assert "user_id" not in session_of(client)


def test_successful_callback_starts_session(client, fake_google):
    response = callback(client)
    assert response.status_code == 302 and response.headers["Location"].endswith("/")
    sess = session_of(client)
    assert SESSION_KEYS <= set(sess)
    assert sess["roles"] == ["dev"] and sess["role_labels"] == ["Developer"]
    assert sess["display_name"] == "Sam Developer"


def test_callback_for_admin_listed_email_caches_administrator(app, client, fake_google):
    app.config["ADMIN_EMAILS"] = "dev@example.edu"
    callback(client)
    sess = session_of(client)
    assert sess["roles"] == ["admin", "dev"]
    assert sess["role_labels"] == ["Administrator", "Developer"]
    page = client.get("/").data
    assert b"<li>Administrator</li>" in page and b"Grant Project Lead" not in page
    assert client.get("/roles/grant").status_code == 403


def test_cancelled_sign_in(client, fake_google):
    response = callback(client, error="access_denied")
    assert response.headers["Location"].endswith("/login")
    assert flashed(client) == [message_text("login_cancelled")]
    assert "user_id" not in session_of(client)


def test_other_provider_error(client, fake_google):
    callback(client, error="server_error")
    assert flashed(client) == [message_text("login_failed")]


def test_token_exchange_failure(client, fake_google):
    fake_google.token_error = RuntimeError("mismatching state")
    callback(client)
    assert flashed(client) == [message_text("login_failed")]
    assert "user_id" not in session_of(client)


def test_unverified_email(client, fake_google):
    fake_google.userinfo["email_verified"] = False
    callback(client)
    assert flashed(client) == [message_text("email_unverified")]
    assert "user_id" not in session_of(client)


def test_email_owned_by_another_google_account(client, fake_google, make_user):
    make_user(email="dev@example.edu", sub="someone-else")
    callback(client)
    assert flashed(client) == [message_text("login_failed")]
    sess = session_of(client)
    assert "user_id" not in sess and "roles" not in sess


def test_logout_clears_session_and_keeps_data(client, fake_google):
    callback(client)
    response = client.post("/logout")
    assert response.status_code == 302 and response.headers["Location"].endswith("/login")
    sess = session_of(client)
    assert not (SESSION_KEYS & set(sess))
    assert flashed(client) == [message_text("logged_out")]
    assert db.session.query(User).count() == 1
    assert db.session.query(RoleAssignment).count() == 1


def test_logout_requires_csrf_token(csrf_app, make_user, login_as):
    client = csrf_app.test_client()
    login_as(client, make_user())
    assert client.post("/logout").status_code == 400


# --- US3 ---------------------------------------------------------------------------------------

@pytest.fixture
def stub_login(monkeypatch):
    def _stub(status):
        monkeypatch.setattr("app.auth.routes.complete_login", lambda claims: LoginResult(status))
    return _stub


def test_callback_denied_without_role(client, fake_google, stub_login):
    stub_login(LoginStatus.DENIED_NO_ROLE)
    with client.session_transaction() as sess:
        sess["user_id"] = 99  # leftover values must be cleared
        sess["roles"] = ["dev"]
    response = callback(client)
    assert response.headers["Location"].endswith("/login")
    assert flashed(client) == [message_text("no_role")]
    sess = session_of(client)
    assert "user_id" not in sess and "roles" not in sess


def test_callback_database_error(client, fake_google, stub_login):
    stub_login(LoginStatus.ERROR)
    callback(client)
    assert flashed(client) == [message_text("login_failed")]
    assert "user_id" not in session_of(client)


def test_real_no_role_user_is_denied(client, fake_google, make_user):
    make_user(email="dev@example.edu", sub="google-sub-1", roles=())
    callback(client)
    assert flashed(client) == [message_text("no_role")]
    assert "user_id" not in session_of(client)


# --- Security (T046) ---------------------------------------------------------------------------

def test_session_cookie_flags_in_production_settings(app, client, fake_google):
    app.config["SESSION_COOKIE_SECURE"] = True
    response = callback(client)
    cookie = next(h for h in response.headers.getlist("Set-Cookie") if h.startswith("session="))
    assert "Secure" in cookie and "HttpOnly" in cookie and "SameSite=Lax" in cookie


def test_logs_never_contain_tokens(client, fake_google, caplog):
    caplog.set_level(logging.DEBUG)
    callback(client)
    fake_google.token_error = RuntimeError("boom")
    callback(client)
    text = caplog.text
    assert caplog.records, "expected login events to be logged"
    for secret in (FAKE_ACCESS_TOKEN, FAKE_ID_TOKEN, "GOCSPX", "test-client-secret"):
        assert secret not in text


# --- 004 Email Invites: back to the project after login ----------------------------------------

@pytest.fixture
def project(make_user, make_project):
    return make_project(make_user(email="lead@example.edu"), "Sprint Board")


def _location(response):
    assert response.status_code == 302
    return response.headers["Location"].removeprefix("http://localhost")


def test_invited_person_lands_on_the_project_once(client, fake_google, project, make_invitation):
    make_invitation(project, "dev@example.edu")
    assert _location(client.get(f"/projects/{project.id}")) == "/login"
    assert _location(callback(client)) == f"/projects/{project.id}"
    assert client.get(f"/projects/{project.id}").status_code == 200
    client.post("/logout")
    assert _location(callback(client)) == "/"


def test_expired_session_also_returns_to_the_project(client, fake_google, project, make_member, make_user, login_as):
    user = make_user(email="dev@example.edu", sub="google-sub-1")
    make_member(project, user)
    login_as(client, user, login_at=datetime.now(timezone.utc) - timedelta(days=8))
    client.get(f"/projects/{project.id}")
    assert _location(callback(client)) == f"/projects/{project.id}"


@pytest.mark.parametrize("problem", ["cancelled", "failed"])
def test_unsuccessful_login_keeps_the_project(client, fake_google, project, problem):
    client.get(f"/projects/{project.id}")
    if problem == "cancelled":
        callback(client, error="access_denied")
    else:
        fake_google.token_error = RuntimeError("boom")
        callback(client)
        fake_google.token_error = None
    assert _location(callback(client)) == f"/projects/{project.id}"


def test_signing_in_with_another_address_shows_not_found(client, fake_google, project, make_invitation):
    make_invitation(project, "invited@example.edu")
    client.get(f"/projects/{project.id}")
    response = client.get(_location(callback(client)))
    missing = client.get("/projects/999999")
    assert response.status_code == missing.status_code == 404 and same_page(response, missing)


def test_other_pages_and_posts_still_lead_to_the_landing_page(client, fake_google, project):
    client.get(f"/projects/{project.id}/stories/new")
    client.get("/projects/new")
    client.post(f"/projects/{project.id}/invitations", data={"email": "x@example.edu"})
    assert _location(callback(client)) == "/"


def test_logging_out_forgets_the_project(client, fake_google, project):
    client.get(f"/projects/{project.id}")
    with client.session_transaction() as sess:
        remembered = sess["next_project_id"]
    callback(client)
    with client.session_transaction() as sess:
        sess["next_project_id"] = remembered
    client.post("/logout")
    assert _location(callback(client)) == "/"


@pytest.mark.parametrize("has_account", [False, True])
def test_joining_from_an_email_welcomes_them_and_lists_them(
    app, client, fake_google, fake_gmail, make_user, make_project, login_as, has_account
):
    """The whole path: invite, open the emailed link, sign in, and appear under Developers."""
    owner = make_user(email="lead@example.edu")
    project = make_project(owner, "Sprint Board")
    if has_account:
        make_user(email="dev@example.edu", sub="google-sub-1", display_name="Sam Developer")
    owner_client = app.test_client()
    login_as(owner_client, owner)
    owner_client.post(f"/projects/{project.id}/invitations", data={"email": "dev@example.edu"})

    link = re.search(r"https://board\.example\.com(/projects/\d+)", fake_gmail.text()).group(1)
    assert _location(client.get(link)) == "/login"
    page = client.get(_location(callback(client))).get_data(as_text=True)
    assert "<dialog open" in page and "You're joining Sprint Board" in page

    owner_page = owner_client.get(link).get_data(as_text=True)
    developers = re.search(r"<h3>Developers</h3>\s*<ul[^>]*>(.*?)</ul>", owner_page, re.S).group(1)
    assert "Sam Developer" in developers and "dev@example.edu" in developers
    assert "Pending invitations" not in owner_page


def test_person_already_on_another_project_sees_the_popup_for_the_new_one(
    app, client, fake_google, fake_gmail, make_user, make_project, make_member, login_as
):
    owner = make_user(email="lead@example.edu")
    old, new = make_project(owner, "Old project"), make_project(owner, "New project")
    sam = make_user(email="dev@example.edu", sub="google-sub-1")
    make_member(old, sam)
    login_as(client, sam)
    client.get(f"/projects/{old.id}")  # already saw that project's pop-up
    owner_client = app.test_client()
    login_as(owner_client, owner)
    owner_client.post(f"/projects/{new.id}/invitations", data={"email": sam.email})

    page = client.get(f"/projects/{new.id}").get_data(as_text=True)  # still signed in, no new login
    assert "<dialog open" in page and "You're joining New project" in page
    assert "<dialog" not in client.get(f"/projects/{old.id}").get_data(as_text=True)
