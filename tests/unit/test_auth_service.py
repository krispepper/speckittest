from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models import ADMINISTRATOR, DEVELOPER, PROJECT_LEAD, ProjectInvitation, ProjectMember, RoleAssignment, User
from app.services.auth_service import LoginStatus, complete_login, parse_email_list

NOW = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)


def claims(**overrides):
    base = {"sub": "sub-1", "email": "Sam@Example.EDU", "email_verified": True, "name": "Sam Developer"}
    base.update(overrides)
    return base


def assignments(user_id):
    return {a.role: a for a in db.session.scalars(select(RoleAssignment).where(RoleAssignment.user_id == user_id))}


# --- US1 ---------------------------------------------------------------------------------------

def test_new_user_gets_developer_by_default(app):
    result = complete_login(claims(), now=NOW)
    assert result.status is LoginStatus.OK
    user = result.user
    assert user.email == "sam@example.edu"
    assert user.display_name == "Sam Developer"
    assert user.created_by_user_id is None
    assert [r.name for r in result.roles] == [DEVELOPER]
    assert [r.display_label for r in result.roles] == ["Developer"]
    developer = assignments(user.id)[DEVELOPER]
    assert developer.granted_via == "default" and developer.granted_by_user_id is None


def test_display_name_falls_back_to_email_and_is_cut_to_255(app):
    assert complete_login(claims(name=None)).user.display_name == "sam"
    long = complete_login(claims(sub="sub-2", email="x@example.edu", name="N" * 400)).user
    assert len(long.display_name) == 255


def test_returning_user_is_recognised_by_sub(app):
    first = complete_login(claims(), now=NOW).user
    later = NOW + timedelta(days=1)
    again = complete_login(claims(email="sam.new@example.edu", name="Sam N"), now=later)
    assert again.status is LoginStatus.OK
    assert again.user.id == first.id
    assert db.session.query(User).count() == 1
    assert again.user.email == "sam.new@example.edu"
    assert again.user.display_name == "Sam N"
    assert again.user.last_login_at.replace(tzinfo=timezone.utc) == later
    assert list(assignments(first.id)) == [DEVELOPER]


def test_email_held_by_another_account_is_rejected(app):
    complete_login(claims(sub="sub-1", email="shared@example.edu"))
    result = complete_login(claims(sub="sub-2", email="SHARED@example.edu"))
    assert result.status is LoginStatus.EMAIL_CONFLICT
    assert db.session.query(User).count() == 1


@pytest.mark.parametrize("verified", [False, None, "false"])
def test_unverified_email_is_rejected(app, verified):
    result = complete_login(claims(email_verified=verified))
    assert result.status is LoginStatus.EMAIL_UNVERIFIED
    assert db.session.query(User).count() == 0


def test_string_true_counts_as_verified(app):
    assert complete_login(claims(email_verified="true")).status is LoginStatus.OK


def test_missing_claims_is_an_error(app):
    assert complete_login(claims(sub="")).status is LoginStatus.ERROR


# --- US2 / FR-009 ------------------------------------------------------------------------------

def test_parse_email_list():
    assert parse_email_list(" Lead@X.edu, ,other@y.com ,") == {"lead@x.edu", "other@y.com"}
    assert parse_email_list(None) == frozenset()


def test_listed_email_gets_project_lead_and_developer(app):
    app.config["PROJECT_LEAD_EMAILS"] = "  SAM@example.edu , other@x.com"
    result = complete_login(claims())
    assert [r.name for r in result.roles] == [DEVELOPER, PROJECT_LEAD]
    assert assignments(result.user.id)[PROJECT_LEAD].granted_via == "lead_list"
    assert assignments(result.user.id)[DEVELOPER].granted_via == "default"


def test_unlisted_email_gets_only_developer(app):
    app.config["PROJECT_LEAD_EMAILS"] = "someone@else.edu"
    assert [r.name for r in complete_login(claims()).roles] == [DEVELOPER]


def test_listed_user_gets_no_duplicate_project_lead(app):
    app.config["PROJECT_LEAD_EMAILS"] = "sam@example.edu"
    complete_login(claims())
    result = complete_login(claims())
    assert db.session.query(RoleAssignment).filter_by(user_id=result.user.id, role=PROJECT_LEAD).count() == 1


def test_removing_email_from_list_does_not_revoke(app):
    app.config["PROJECT_LEAD_EMAILS"] = "sam@example.edu"
    complete_login(claims())
    app.config["PROJECT_LEAD_EMAILS"] = ""
    assert [r.name for r in complete_login(claims()).roles] == [DEVELOPER, PROJECT_LEAD]


# --- US2 / FR-011 ------------------------------------------------------------------------------

def test_admin_listed_email_gets_administrator_and_developer(app):
    app.config["ADMIN_EMAILS"] = "  SAM@example.edu , ops@x.com"
    result = complete_login(claims())
    assert result.status is LoginStatus.OK
    assert [r.name for r in result.roles] == [ADMINISTRATOR, DEVELOPER]
    assert [r.display_label for r in result.roles] == ["Administrator", "Developer"]
    rows = assignments(result.user.id)
    assert rows[ADMINISTRATOR].granted_via == "admin_list"
    assert rows[ADMINISTRATOR].granted_by_user_id is None
    assert rows[DEVELOPER].granted_via == "default"


def test_admin_list_does_not_grant_project_lead(app):
    app.config["ADMIN_EMAILS"] = "sam@example.edu"
    result = complete_login(claims())
    assert PROJECT_LEAD not in assignments(result.user.id)


def test_project_lead_list_does_not_grant_administrator(app):
    app.config["PROJECT_LEAD_EMAILS"] = "sam@example.edu"
    result = complete_login(claims())
    assert ADMINISTRATOR not in assignments(result.user.id)


def test_email_on_both_lists_gets_all_three_roles(app):
    app.config["PROJECT_LEAD_EMAILS"] = "sam@example.edu"
    app.config["ADMIN_EMAILS"] = "Sam@Example.edu"
    result = complete_login(claims())
    assert [r.name for r in result.roles] == [ADMINISTRATOR, DEVELOPER, PROJECT_LEAD]
    rows = assignments(result.user.id)
    assert {role: row.granted_via for role, row in rows.items()} == {
        DEVELOPER: "default",
        PROJECT_LEAD: "lead_list",
        ADMINISTRATOR: "admin_list",
    }


def test_admin_listed_user_gets_no_duplicate_administrator(app):
    app.config["ADMIN_EMAILS"] = "sam@example.edu"
    complete_login(claims())
    result = complete_login(claims())
    assert db.session.query(RoleAssignment).filter_by(user_id=result.user.id, role=ADMINISTRATOR).count() == 1


def test_returning_user_added_to_admin_list_gets_administrator(app):
    user = complete_login(claims()).user
    app.config["ADMIN_EMAILS"] = "sam@example.edu"
    result = complete_login(claims())
    assert result.user.id == user.id
    assert [r.name for r in result.roles] == [ADMINISTRATOR, DEVELOPER]


def test_removing_email_from_admin_list_does_not_revoke(app):
    app.config["ADMIN_EMAILS"] = "sam@example.edu"
    complete_login(claims())
    app.config["ADMIN_EMAILS"] = ""
    assert [r.name for r in complete_login(claims()).roles] == [ADMINISTRATOR, DEVELOPER]


# --- US3 ---------------------------------------------------------------------------------------

def test_returning_user_with_no_roles_is_denied(app):
    user = complete_login(claims()).user
    db.session.query(RoleAssignment).filter_by(user_id=user.id).delete()
    db.session.commit()
    result = complete_login(claims(name="Renamed"))
    assert result.status is LoginStatus.DENIED_NO_ROLE
    assert assignments(user.id) == {}
    assert db.session.get(User, user.id).display_name == "Renamed"  # identity refresh still saved


def test_failed_default_role_insert_rolls_back_everything(app, monkeypatch):
    def broken_commit():
        raise SQLAlchemyError("boom")

    monkeypatch.setattr(db.session, "commit", broken_commit)
    result = complete_login(claims())
    assert result.status is LoginStatus.ERROR
    monkeypatch.undo()
    assert db.session.query(User).count() == 0
    assert db.session.query(RoleAssignment).count() == 0


# --- 004 Email Invites: accepting invitations at login -----------------------------------------

@pytest.fixture
def lead(make_user):
    return make_user(email="lead@example.edu", sub="lead-sub")


def _on(user):
    return {m.project_id for m in db.session.query(ProjectMember).filter_by(user_id=user.id)}


def _pending_emails():
    return sorted(i.email for i in db.session.query(ProjectInvitation))


def test_first_login_accepts_every_invitation_for_that_address(lead, make_project, make_invitation, caplog):
    first, second, third = (make_project(lead, name) for name in ("First", "Second", "Third"))
    make_invitation(first, "sam@example.edu")
    make_invitation(second, "sam@example.edu")
    make_invitation(third, "else@example.edu")
    with caplog.at_level("INFO", logger="app"):
        result = complete_login(claims())
    assert result.status is LoginStatus.OK and [r.name for r in result.roles] == [DEVELOPER]
    assert _on(result.user) == {first.id, second.id}
    assert {m.added_by_user_id for m in db.session.query(ProjectMember)} == {lead.id}
    assert _pending_emails() == ["else@example.edu"]
    assert f"invitation_accepted user={result.user.id} project={first.id}" in caplog.text


def test_later_login_accepts_invitations_for_the_current_address(lead, make_project, make_invitation):
    user = complete_login(claims()).user
    project = make_project(lead)
    make_invitation(project, "sam.new@example.edu")
    complete_login(claims())
    assert _on(user) == set()
    complete_login(claims(email="Sam.New@example.edu"))  # their Google address changed
    assert _on(user) == {project.id} and _pending_emails() == []


def test_invitation_to_a_project_they_are_already_on_or_own_is_only_deleted(
    lead, make_project, make_invitation, make_member
):
    sam = complete_login(claims()).user
    joined, owned = make_project(lead), make_project(sam, "Mine")
    make_member(joined, sam)
    make_invitation(joined, sam.email)
    make_invitation(owned, sam.email)
    assert complete_login(claims()).status is LoginStatus.OK
    assert _on(sam) == {joined.id} and _pending_emails() == []


def test_unverified_address_accepts_nothing(lead, make_project, make_invitation):
    make_invitation(make_project(lead), "sam@example.edu")
    assert complete_login(claims(email_verified=False)).status is LoginStatus.EMAIL_UNVERIFIED
    assert _pending_emails() == ["sam@example.edu"]


def test_database_error_while_accepting_changes_nothing(lead, make_project, make_invitation, monkeypatch):
    make_invitation(make_project(lead), "sam@example.edu")

    def boom(user):
        raise SQLAlchemyError("db down")

    monkeypatch.setattr("app.services.auth_service.accept_invitations", boom)
    assert complete_login(claims()).status is LoginStatus.ERROR
    assert db.session.query(User).count() == 1 and _pending_emails() == ["sam@example.edu"]
