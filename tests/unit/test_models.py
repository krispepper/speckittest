from datetime import datetime, timezone

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import PROJECT_LEAD, STUDENT, Role, RoleAssignment, User


def _user(sub="s1", email="a@example.edu"):
    return User(google_sub=sub, email=email, display_name="A", last_login_at=datetime.now(timezone.utc))


def test_seeded_roles(app):
    roles = {r.name: r for r in db.session.query(Role).all()}
    assert set(roles) == {STUDENT, PROJECT_LEAD}
    assert roles[STUDENT].display_label == "Student"
    assert roles[PROJECT_LEAD].display_label == "Project Lead"
    assert all(r.created_by_user_id is None and r.created_at is not None for r in roles.values())


def test_foreign_keys_are_enforced(app):
    assert db.session.execute(text("PRAGMA foreign_keys")).scalar() == 1


def test_duplicate_assignment_fails(make_user):
    user = make_user(roles=(STUDENT,))
    db.session.add(RoleAssignment(user_id=user.id, role=STUDENT, granted_via="default"))
    with pytest.raises(IntegrityError):
        db.session.commit()


def test_assignment_to_unknown_role_fails(make_user):
    user = make_user(roles=())
    db.session.add(RoleAssignment(user_id=user.id, role="wizard", granted_via="default"))
    with pytest.raises(IntegrityError):
        db.session.commit()


def test_deleting_assigned_role_is_restricted(make_user):
    make_user(roles=(STUDENT,))
    with pytest.raises(IntegrityError):
        db.session.execute(text("DELETE FROM roles WHERE name = 'student'"))
        db.session.commit()


def test_invalid_granted_via_fails(make_user):
    user = make_user(roles=())
    db.session.add(RoleAssignment(user_id=user.id, role=STUDENT, granted_via="magic"))
    with pytest.raises(IntegrityError):
        db.session.commit()


def test_granted_by_only_allowed_on_granted_rows(make_user):
    lead = make_user(email="lead@example.edu", roles=(PROJECT_LEAD,))
    user = make_user(email="b@example.edu", roles=())
    db.session.add(RoleAssignment(user_id=user.id, role=STUDENT, granted_via="default", granted_by_user_id=lead.id))
    with pytest.raises(IntegrityError):
        db.session.commit()


def test_role_name_format_is_checked(app):
    db.session.add(Role(name="Bad Name", display_label="Bad"))
    with pytest.raises(IntegrityError):
        db.session.commit()


@pytest.mark.parametrize("field", ["email", "google_sub"])
def test_user_unique_fields(app, field):
    db.session.add(_user(sub="s1", email="a@example.edu"))
    db.session.commit()
    other = {"sub": "s2", "email": "b@example.edu"}
    other["sub" if field == "google_sub" else "email"] = "s1" if field == "google_sub" else "a@example.edu"
    db.session.add(_user(**other))
    with pytest.raises(IntegrityError):
        db.session.commit()


def test_deleting_a_user_cascades_and_clears_creator_links(make_user):
    lead = make_user(email="lead@example.edu", roles=(PROJECT_LEAD,))
    grantee = make_user(email="g@example.edu", roles=(STUDENT,))
    db.session.add(RoleAssignment(user_id=grantee.id, role=PROJECT_LEAD, granted_via="granted", granted_by_user_id=lead.id))
    db.session.add(Role(name="mentor", display_label="Mentor", created_by_user_id=lead.id))
    created = User(google_sub="s-new", email="new@example.edu", display_name="N",
                   created_by_user_id=lead.id, last_login_at=datetime.now(timezone.utc))
    db.session.add(created)
    db.session.commit()
    lead_id = lead.id

    db.session.execute(text("DELETE FROM users WHERE id = :id"), {"id": lead_id})
    db.session.commit()
    db.session.expire_all()

    assert db.session.query(RoleAssignment).filter_by(user_id=lead_id).count() == 0
    grant = db.session.get(RoleAssignment, (grantee.id, PROJECT_LEAD))
    assert grant.granted_by_user_id is None
    assert db.session.get(Role, "mentor").created_by_user_id is None
    assert db.session.get(User, created.id).created_by_user_id is None


def test_user_roles_property_is_sorted(make_user):
    user = make_user(roles=(STUDENT, PROJECT_LEAD))
    assert [r.name for r in user.roles] == [PROJECT_LEAD, STUDENT]


def test_migration_matches_models(app):
    """Drift check: the migrated schema must match the models."""
    with db.engine.connect() as connection:
        diff = compare_metadata(MigrationContext.configure(connection), db.metadata)
    assert diff == []
