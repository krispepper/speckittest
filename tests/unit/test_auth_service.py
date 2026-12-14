from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models import PROJECT_LEAD, STUDENT, RoleAssignment, User
from app.services.auth_service import LoginStatus, complete_login, parse_project_lead_emails

NOW = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)


def claims(**overrides):
    base = {"sub": "sub-1", "email": "Sam@Example.EDU", "email_verified": True, "name": "Sam Student"}
    base.update(overrides)
    return base


def assignments(user_id):
    return {a.role: a for a in db.session.scalars(select(RoleAssignment).where(RoleAssignment.user_id == user_id))}


# --- US1 ---------------------------------------------------------------------------------------

def test_new_user_gets_student_by_default(app):
    result = complete_login(claims(), now=NOW)
    assert result.status is LoginStatus.OK
    user = result.user
    assert user.email == "sam@example.edu"
    assert user.display_name == "Sam Student"
    assert user.created_by_user_id is None
    assert [r.name for r in result.roles] == [STUDENT]
    assert [r.display_label for r in result.roles] == ["Student"]
    student = assignments(user.id)[STUDENT]
    assert student.granted_via == "default" and student.granted_by_user_id is None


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
    assert list(assignments(first.id)) == [STUDENT]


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

def test_parse_project_lead_emails():
    assert parse_project_lead_emails(" Lead@X.edu, ,other@y.com ,") == {"lead@x.edu", "other@y.com"}
    assert parse_project_lead_emails(None) == frozenset()


def test_listed_email_gets_project_lead_and_student(app):
    app.config["PROJECT_LEAD_EMAILS"] = "  SAM@example.edu , other@x.com"
    result = complete_login(claims())
    assert [r.name for r in result.roles] == [PROJECT_LEAD, STUDENT]
    assert assignments(result.user.id)[PROJECT_LEAD].granted_via == "config_list"


def test_unlisted_email_gets_only_student(app):
    app.config["PROJECT_LEAD_EMAILS"] = "someone@else.edu"
    assert [r.name for r in complete_login(claims()).roles] == [STUDENT]


def test_listed_user_gets_no_duplicate_project_lead(app):
    app.config["PROJECT_LEAD_EMAILS"] = "sam@example.edu"
    complete_login(claims())
    result = complete_login(claims())
    assert db.session.query(RoleAssignment).filter_by(user_id=result.user.id, role=PROJECT_LEAD).count() == 1


def test_removing_email_from_list_does_not_revoke(app):
    app.config["PROJECT_LEAD_EMAILS"] = "sam@example.edu"
    complete_login(claims())
    app.config["PROJECT_LEAD_EMAILS"] = ""
    assert [r.name for r in complete_login(claims()).roles] == [PROJECT_LEAD, STUDENT]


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
