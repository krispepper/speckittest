import re
from datetime import datetime, timezone

import pytest
import requests
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.messages import message_text
from app.models import ADMINISTRATOR, DEVELOPER, PROJECT_LEAD, InvitationEmail, ProjectInvitation, ProjectMember, Story
from tests.conftest import same_page


@pytest.fixture
def owner(make_user):
    return make_user(email="lead@example.edu", roles=(DEVELOPER, PROJECT_LEAD), display_name="Lee Lead")


@pytest.fixture
def project(owner, make_project):
    return make_project(owner, "Sprint Board")


@pytest.fixture
def owner_client(client, owner, login_as):
    login_as(client, owner)
    return client


@pytest.fixture
def sam(make_user):
    return make_user(email="sam@example.edu", display_name="Sam Developer")


def _invite(client, project, email, **extra):
    return client.post(f"/projects/{project.id}/invitations", data={"email": email, **extra})


def _html(response):
    return response.get_data(as_text=True).replace("&#39;", "'")


def _shown_after(client, response, project):
    """The project page the response redirects to."""
    assert response.status_code == 302 and response.headers["Location"].endswith(f"/projects/{project.id}")
    return _html(client.get(response.headers["Location"]))


def _claimed_just_now(project, count=1, email="new@example.edu"):
    db.session.add_all(
        InvitationEmail(project_id=project.id, sender_user_id=project.owner_user_id,
                        email=email, claimed_at=datetime.now(timezone.utc))
        for _ in range(count)
    )
    db.session.commit()


def _break_commit(monkeypatch):
    def boom():
        raise SQLAlchemyError("db down")

    monkeypatch.setattr(db.session, "commit", boom)


# --- US1: invite -------------------------------------------------------------------------------

def test_inviting_a_person_with_an_account(fake_gmail, owner_client, project, sam):
    html = _shown_after(owner_client, _invite(owner_client, project, "SAM@example.edu"), project)
    assert message_text("invite_added") in html and "Sam Developer" in html
    assert db.session.query(ProjectMember).one().user_id == sam.id


def test_inviting_a_person_without_an_account(fake_gmail, owner_client, project):
    html = _shown_after(owner_client, _invite(owner_client, project, "new@example.edu"), project)
    assert message_text("invite_sent") in html and "Pending invitations" in html


@pytest.mark.parametrize(
    "email,key",
    [
        ("", "invite_email_invalid"), ("  a,b@example.edu ", "invite_email_invalid"),
        ("lead@example.edu", "invite_self"), ("sam@example.edu", "invite_already_member"),
    ],
)
def test_rejected_address_is_explained_and_kept(fake_gmail, owner_client, project, sam, make_member, email, key):
    make_member(project, sam)
    response = _invite(owner_client, project, email)
    html = _html(response)
    assert response.status_code == 200
    tag = re.search(r'<input[^>]*\bid="email"[^>]*>', html).group(0)
    assert f'value="{email}"' in tag and 'aria-invalid="true"' in tag and "email-error" in tag
    assert re.search(rf'id="email-error"[^>]*>\s*{re.escape(message_text(key))}', html)
    assert db.session.query(ProjectInvitation).count() == 0 and fake_gmail.requests == []


@pytest.mark.parametrize(
    "problem,added_key,invited_key",
    [
        ("failed", "invite_added_not_emailed", "invite_not_emailed"),
        ("unknown", "invite_added_not_emailed", "invite_not_emailed"),
        ("too soon", "invite_added_not_emailed", "invite_too_soon"),
        ("daily limit", "invite_added_not_emailed", "invite_daily_limit"),
    ],
)
def test_owner_is_told_when_no_email_went_out(
    fake_gmail, owner_client, project, sam, problem, added_key, invited_key
):
    if problem == "failed":
        fake_gmail.token_answer = (400, {"error": "invalid_grant"})
    elif problem == "unknown":
        fake_gmail.send_answer = requests.ReadTimeout()
    elif problem == "too soon":
        _claimed_just_now(project)
        _claimed_just_now(project, email=sam.email)
    else:
        _claimed_just_now(project, 50, "other@example.edu")
    assert message_text(added_key) in _shown_after(owner_client, _invite(owner_client, project, sam.email), project)
    html = _shown_after(owner_client, _invite(owner_client, project, "new@example.edu"), project)
    assert message_text(invited_key) in html
    assert db.session.query(ProjectMember).count() == db.session.query(ProjectInvitation).count() == 1


def test_save_failure_keeps_the_form(fake_gmail, owner_client, project, monkeypatch):
    _break_commit(monkeypatch)
    response = _invite(owner_client, project, "new@example.edu")
    html = _html(response)
    assert response.status_code == 200 and message_text("invite_save_failed") in html
    assert 'value="new@example.edu"' in html


def test_extra_fields_are_ignored(fake_gmail, owner_client, project, owner, sam, make_project):
    other = make_project(sam, "Not theirs")
    _invite(owner_client, project, "new@example.edu", project_id=other.id, invited_by_user_id=sam.id)
    invitation = db.session.query(ProjectInvitation).one()
    assert (invitation.project_id, invitation.invited_by_user_id) == (project.id, owner.id)


# --- US1: send again ---------------------------------------------------------------------------

def _act(client, project, path):
    return client.post(f"/projects/{project.id}/{path}")


def test_sending_again(fake_gmail, owner_client, project, make_invitation):
    path = f"invitations/{make_invitation(project, 'new@example.edu').id}/send"
    assert message_text("invite_sent") in _shown_after(owner_client, _act(owner_client, project, path), project)
    assert message_text("invite_too_soon") in _shown_after(owner_client, _act(owner_client, project, path), project)
    assert len(fake_gmail.messages) == 1


def test_sending_again_when_no_longer_pending(fake_gmail, owner_client, project):
    html = _shown_after(owner_client, _act(owner_client, project, "invitations/999/send"), project)
    assert message_text("invitation_gone") in html


def test_sending_again_database_error(fake_gmail, owner_client, project, make_invitation, monkeypatch):
    path = f"invitations/{make_invitation(project, 'new@example.edu').id}/send"
    _break_commit(monkeypatch)
    assert message_text("people_change_failed") in _shown_after(
        owner_client, _act(owner_client, project, path), project
    )


# --- Access to every route ---------------------------------------------------------------------

PATHS = [
    "invitations",
    "invitations/{invitation}/send",
    "invitations/{invitation}/cancel",
    "developers/{user}/remove",
]


@pytest.fixture
def paths(project, sam, make_member, make_invitation):
    make_member(project, sam)
    invitation = make_invitation(project, "new@example.edu")
    return [path.format(invitation=invitation.id, user=sam.id) for path in PATHS]


def _nothing_changed():
    return db.session.query(ProjectMember).count() == db.session.query(ProjectInvitation).count() == 1


def test_developers_on_the_project_are_refused(fake_gmail, client, project, sam, paths, login_as):
    login_as(client, sam)
    for path in paths:
        response = client.post(f"/projects/{project.id}/{path}", data={"email": "x@example.edu"})
        assert response.status_code == 403
    assert _nothing_changed() and fake_gmail.requests == []


@pytest.mark.parametrize("roles", [(DEVELOPER, PROJECT_LEAD), (ADMINISTRATOR, DEVELOPER)])
def test_everyone_else_sees_not_found(fake_gmail, client, project, make_user, paths, login_as, roles):
    login_as(client, make_user(email="other@example.edu", roles=roles))
    missing = client.get("/projects/999999")
    for path in paths:
        for project_id in (project.id, 999999, 2147483648):
            response = client.post(f"/projects/{project_id}/{path}", data={"email": "x@example.edu"})
            assert response.status_code == 404 and same_page(response, missing)
    assert _nothing_changed() and fake_gmail.requests == []


def test_anonymous_is_redirected_to_login(fake_gmail, client, project, paths):
    for path in paths:
        response = client.post(f"/projects/{project.id}/{path}", data={"email": "x@example.edu"})
        assert response.status_code == 302 and response.headers["Location"].endswith("/login")
    assert _nothing_changed() and fake_gmail.requests == []


# --- US4: cancel and remove --------------------------------------------------------------------

def test_cancelling(owner_client, project, make_invitation):
    path = f"invitations/{make_invitation(project, 'new@example.edu').id}/cancel"
    html = _shown_after(owner_client, _act(owner_client, project, path), project)
    assert message_text("invitation_cancelled") in html and "new@example.edu" not in html
    assert message_text("invitation_gone") in _shown_after(owner_client, _act(owner_client, project, path), project)


def test_removing(owner_client, project, sam, make_member):
    make_member(project, sam)
    path = f"developers/{sam.id}/remove"
    html = _shown_after(owner_client, _act(owner_client, project, path), project)
    assert message_text("developer_removed") in html and "Sam Developer" not in html
    assert message_text("developer_gone") in _shown_after(owner_client, _act(owner_client, project, path), project)


@pytest.mark.parametrize("path", ["invitations/{invitation}/cancel", "developers/{user}/remove"])
def test_undo_database_error(owner_client, project, sam, make_member, make_invitation, monkeypatch, path):
    make_member(project, sam)
    path = path.format(invitation=make_invitation(project, "new@example.edu").id, user=sam.id)
    _break_commit(monkeypatch)
    assert message_text("people_change_failed") in _shown_after(
        owner_client, _act(owner_client, project, path), project
    )


def test_removed_developer_loses_access_at_once(app, owner_client, project, sam, make_member, login_as):
    make_member(project, sam)
    sam_client = app.test_client()
    login_as(sam_client, sam)
    form = _html(sam_client.get(f"/projects/{project.id}/stories/new"))
    token = re.search(r'name="form_token" value="([^"]+)"', form).group(1)
    _act(owner_client, project, f"developers/{sam.id}/remove")
    assert sam_client.get(f"/projects/{project.id}").status_code == 404
    late = sam_client.post(f"/projects/{project.id}/stories", data={"title": "Late", "form_token": token})
    assert late.status_code == 404 and db.session.query(Story).count() == 0
