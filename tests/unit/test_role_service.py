import pytest
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models import GRANTED_VIA_GRANTED, PROJECT_LEAD, DEVELOPER, RoleAssignment
from app.services.role_service import GrantStatus, grant_project_lead


@pytest.fixture
def lead(make_user):
    return make_user(email="lead@example.edu", roles=(DEVELOPER, PROJECT_LEAD))


def test_grant_inserts_project_lead(lead, make_user):
    target = make_user(email="b@example.edu", roles=(DEVELOPER,))
    result = grant_project_lead(lead.id, "b@example.edu")
    assert result.status is GrantStatus.GRANTED and result.user.id == target.id
    row = db.session.get(RoleAssignment, (target.id, PROJECT_LEAD))
    assert row.granted_via == GRANTED_VIA_GRANTED
    assert row.granted_by_user_id == lead.id


def test_email_lookup_ignores_case_and_whitespace(lead, make_user):
    target = make_user(email="b@example.edu", roles=(DEVELOPER,))
    assert grant_project_lead(lead.id, "  B@Example.EDU ").status is GrantStatus.GRANTED
    assert db.session.get(RoleAssignment, (target.id, PROJECT_LEAD)) is not None


def test_unknown_user(lead):
    assert grant_project_lead(lead.id, "nobody@example.edu").status is GrantStatus.UNKNOWN_USER


def test_already_has_role_adds_nothing(lead):
    before = db.session.query(RoleAssignment).count()
    result = grant_project_lead(lead.id, "lead@example.edu")
    assert result.status is GrantStatus.ALREADY_HAS_ROLE
    assert db.session.query(RoleAssignment).count() == before


@pytest.mark.parametrize(
    "email",
    ["", "   ", "no-at-sign", "a@@example.edu", "@example.edu", "a@localhost", "a b@example.edu",
     "a@example.edu.", "x" * 320 + "@example.edu"],
)
def test_invalid_email(lead, email):
    assert grant_project_lead(lead.id, email).status is GrantStatus.INVALID_EMAIL


def test_database_error_rolls_back(lead, make_user, monkeypatch, caplog):
    target = make_user(email="b@example.edu", roles=(DEVELOPER,))

    def boom():
        raise SQLAlchemyError("db down")

    monkeypatch.setattr(db.session, "commit", boom)
    with caplog.at_level("ERROR"):
        result = grant_project_lead(lead.id, "b@example.edu")
    assert result.status is GrantStatus.FAILED
    assert "grant_failed" in caplog.text
    monkeypatch.undo()
    assert db.session.get(RoleAssignment, (target.id, PROJECT_LEAD)) is None
