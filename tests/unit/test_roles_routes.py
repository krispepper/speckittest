import pytest
from flask import url_for
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.messages import message_text
from app.models import ADMINISTRATOR, DEVELOPER, PROJECT_LEAD, RoleAssignment


@pytest.fixture
def lead(make_user):
    return make_user(email="lead@example.edu", roles=(DEVELOPER, PROJECT_LEAD))


@pytest.fixture
def lead_client(app, client, lead, login_as):
    login_as(client, lead)
    return client


def _post(client, email):
    return client.post("/roles/grant", data={"email": email})


def test_anonymous_is_redirected_to_login(app, client):
    for response in (client.get("/roles/grant"), _post(client, "x@example.edu")):
        assert response.status_code == 302
        assert response.headers["Location"].endswith("/login")


def test_developer_only_gets_403(client, make_user, login_as):
    developer = make_user(email="s@example.edu", roles=(DEVELOPER,))
    login_as(client, developer)
    assert client.get("/roles/grant").status_code == 403
    assert _post(client, "lead@example.edu").status_code == 403


def test_administrator_without_lead_gets_403(client, make_user, login_as):
    admin = make_user(email="admin@example.edu", roles=(ADMINISTRATOR, DEVELOPER))
    make_user(email="b@example.edu", roles=(DEVELOPER,))
    login_as(client, admin)
    assert client.get("/roles/grant").status_code == 403
    assert _post(client, "b@example.edu").status_code == 403
    assert db.session.query(RoleAssignment).filter_by(role=PROJECT_LEAD).count() == 0


def test_project_lead_sees_form(lead_client):
    response = lead_client.get("/roles/grant")
    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert "Grant Project Lead" in body and 'name="email"' in body


def test_endpoint_name(app):
    with app.test_request_context():
        assert url_for("roles.grant") == "/roles/grant"


def test_invalid_email_rerenders(lead_client):
    response = _post(lead_client, "not-an-email")
    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert message_text("grant_invalid_email") in body
    assert 'value="not-an-email"' in body


def test_unknown_user_rerenders(lead_client):
    response = _post(lead_client, "nobody@example.edu")
    assert response.status_code == 200
    assert message_text("grant_unknown_user") in response.get_data(as_text=True)


def test_already_has_role_redirects(lead_client):
    response = _post(lead_client, "lead@example.edu")
    assert response.status_code == 302 and response.headers["Location"].endswith("/roles/grant")
    follow = lead_client.get("/roles/grant")
    assert message_text("grant_already_has_role") in follow.get_data(as_text=True)


def test_success_redirects_and_inserts(lead_client, lead, make_user):
    target = make_user(email="b@example.edu", roles=(DEVELOPER,))
    response = _post(lead_client, "B@example.edu")
    assert response.status_code == 302 and response.headers["Location"].endswith("/roles/grant")
    assert message_text("grant_success") in lead_client.get("/roles/grant").get_data(as_text=True)
    row = db.session.get(RoleAssignment, (target.id, PROJECT_LEAD))
    assert row.granted_via == "granted" and row.granted_by_user_id == lead.id


def test_database_error_rerenders(lead_client, make_user, monkeypatch):
    make_user(email="b@example.edu", roles=(DEVELOPER,))

    def boom():
        raise SQLAlchemyError("db down")

    monkeypatch.setattr(db.session, "commit", boom)
    response = _post(lead_client, "b@example.edu")
    assert response.status_code == 200
    assert message_text("grant_failed") in response.get_data(as_text=True)


def test_post_without_csrf_token_is_rejected(csrf_app, make_user, login_as):
    lead = make_user(email="lead@example.edu", roles=(DEVELOPER, PROJECT_LEAD))
    make_user(email="b@example.edu", roles=(DEVELOPER,))
    client = csrf_app.test_client()
    login_as(client, lead)
    response = client.post("/roles/grant", data={"email": "b@example.edu"})
    assert response.status_code == 400
    assert db.session.query(RoleAssignment).filter_by(role=PROJECT_LEAD).count() == 1


def test_grantee_session_keeps_old_roles(app, lead_client, make_user, login_as):
    grantee = make_user(email="b@example.edu", roles=(DEVELOPER,))
    grantee_client = app.test_client()
    login_as(grantee_client, grantee)
    assert _post(lead_client, "b@example.edu").status_code == 302
    with grantee_client.session_transaction() as sess:
        assert sess["roles"] == [DEVELOPER]
        assert sess["role_labels"] == ["Developer"]


def test_address_that_would_reach_two_people_is_invalid(lead_client):
    assert message_text("grant_invalid_email") in _post(lead_client, "a,b@example.edu").get_data(as_text=True)
