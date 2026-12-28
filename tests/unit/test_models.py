import uuid
from datetime import datetime, timedelta, timezone

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import (
    ADMINISTRATOR,
    DEVELOPER,
    PROJECT_LEAD,
    InvitationEmail,
    Project,
    ProjectInvitation,
    ProjectMember,
    Role,
    RoleAssignment,
    Story,
    User,
)


def _user(sub="s1", email="a@example.edu"):
    return User(google_sub=sub, email=email, display_name="A", last_login_at=datetime.now(timezone.utc))


def test_seeded_roles(app):
    roles = {r.name: r for r in db.session.query(Role).all()}
    assert set(roles) == {DEVELOPER, PROJECT_LEAD, ADMINISTRATOR}
    assert (DEVELOPER, PROJECT_LEAD, ADMINISTRATOR) == ("dev", "lead", "admin")
    assert roles[DEVELOPER].display_label == "Developer"
    assert roles[PROJECT_LEAD].display_label == "Project Lead"
    assert roles[ADMINISTRATOR].display_label == "Administrator"
    assert all(r.created_by_user_id is None and r.created_at is not None for r in roles.values())


def test_foreign_keys_are_enforced(app):
    assert db.session.execute(text("PRAGMA foreign_keys")).scalar() == 1


def test_duplicate_assignment_fails(make_user):
    user = make_user(roles=(DEVELOPER,))
    db.session.add(RoleAssignment(user_id=user.id, role=DEVELOPER, granted_via="default"))
    with pytest.raises(IntegrityError):
        db.session.commit()


def test_assignment_to_unknown_role_fails(make_user):
    user = make_user(roles=())
    db.session.add(RoleAssignment(user_id=user.id, role="wizard", granted_via="default"))
    with pytest.raises(IntegrityError):
        db.session.commit()


def test_deleting_assigned_role_is_restricted(make_user):
    make_user(roles=(DEVELOPER,))
    with pytest.raises(IntegrityError):
        db.session.execute(text("DELETE FROM roles WHERE name = 'dev'"))
        db.session.commit()


# "config" + "_list" is the retired pre-FR-011 value (now lead_list); it must be rejected too.
@pytest.mark.parametrize("granted_via", ["magic", "config" + "_list"])
def test_invalid_granted_via_fails(make_user, granted_via):
    user = make_user(roles=())
    db.session.add(RoleAssignment(user_id=user.id, role=DEVELOPER, granted_via=granted_via))
    with pytest.raises(IntegrityError):
        db.session.commit()


@pytest.mark.parametrize(
    "role,granted_via",
    [(DEVELOPER, "default"), (PROJECT_LEAD, "lead_list"), (ADMINISTRATOR, "admin_list")],
)
def test_valid_granted_via_values_pass(make_user, role, granted_via):
    user = make_user(roles=())
    db.session.add(RoleAssignment(user_id=user.id, role=role, granted_via=granted_via))
    db.session.commit()
    assert db.session.get(RoleAssignment, (user.id, role)).granted_via == granted_via


def test_granted_by_only_allowed_on_granted_rows(make_user):
    lead = make_user(email="lead@example.edu", roles=(PROJECT_LEAD,))
    user = make_user(email="b@example.edu", roles=())
    db.session.add(RoleAssignment(user_id=user.id, role=DEVELOPER, granted_via="default", granted_by_user_id=lead.id))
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
    grantee = make_user(email="g@example.edu", roles=(DEVELOPER,))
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
    user = make_user(roles=(DEVELOPER, PROJECT_LEAD))
    assert [r.name for r in user.roles] == [DEVELOPER, PROJECT_LEAD]


def _project(owner_id, **overrides):
    values = {"name": "Sprint Board", "name_key": "sprint board", "sprint_length_weeks": 2, **overrides}
    return Project(owner_user_id=owner_id, **values)


def test_project_is_saved_with_defaults(make_user):
    owner = make_user()
    db.session.add(_project(owner.id))
    db.session.commit()
    project = db.session.query(Project).one()
    assert project.owner == owner
    assert project.description is None and project.created_at is not None


@pytest.mark.parametrize(
    "overrides",
    [{"name": ""}, {"sprint_length_weeks": 0}, {"sprint_length_weeks": 53}, {"sprint_length_weeks": None}],
)
def test_invalid_project_values_fail(make_user, overrides):
    db.session.add(_project(make_user().id, **overrides))
    with pytest.raises(IntegrityError):
        db.session.commit()


@pytest.mark.parametrize("owner_id", [None, 999])
def test_project_needs_an_existing_owner(app, owner_id):
    db.session.add(_project(owner_id))
    with pytest.raises(IntegrityError):
        db.session.commit()


def test_project_name_key_is_unique_per_owner(make_user):
    first, second = make_user(email="a@example.edu"), make_user(email="b@example.edu")
    db.session.add_all([_project(first.id), _project(second.id)])
    db.session.commit()
    db.session.add(_project(first.id, name="SPRINT BOARD"))
    with pytest.raises(IntegrityError):
        db.session.commit()


def test_project_created_at_is_shown_in_utc():
    five_hours_behind = timezone(timedelta(hours=-5))
    project = Project(created_at=datetime(2026, 12, 28, 21, 0, tzinfo=five_hours_behind))
    assert project.created_at_utc == datetime(2026, 12, 29, 2, 0, tzinfo=timezone.utc)
    assert project.created_at_utc.day == 29


def test_deleting_a_project_owner_is_restricted(make_user):
    owner = make_user()
    db.session.add(_project(owner.id))
    db.session.commit()
    with pytest.raises(IntegrityError):
        db.session.execute(text("DELETE FROM users WHERE id = :id"), {"id": owner.id})
        db.session.commit()


def _story(project, **overrides):
    values = {"creator_user_id": project.owner_user_id, "title": "Log in", "form_token": uuid.uuid4(), **overrides}
    return Story(**{"project_id": project.id, **values})


@pytest.mark.parametrize("points", [None, 1, 2, 3, 5, 8, 13, 21])
def test_story_is_saved(make_user, make_project, points):
    project = make_project(make_user())
    db.session.add(_story(project, points=points))
    db.session.commit()
    story = db.session.query(Story).one()
    assert (story.project, story.creator, story.points) == (project, project.owner, points)
    assert story.description is None
    assert story.created_at_utc.tzinfo == timezone.utc


@pytest.mark.parametrize(
    "overrides",
    [
        {"title": ""}, {"title": None}, {"points": 0}, {"points": 4}, {"points": 22}, {"form_token": None},
        {"project_id": None}, {"project_id": 999}, {"creator_user_id": None}, {"creator_user_id": 999},
    ],
)
def test_invalid_story_values_fail(make_user, make_project, overrides):
    db.session.add(_story(make_project(make_user()), **overrides))
    with pytest.raises(IntegrityError):
        db.session.commit()


def test_story_form_token_is_unique_per_project(make_user, make_project):
    owner, token = make_user(), uuid.uuid4()
    first, second = make_project(owner, "First"), make_project(owner, "Second")
    db.session.add_all([_story(first, form_token=token), _story(second, form_token=token), _story(first)])
    db.session.commit()  # another project may hold the same token, and titles may repeat
    db.session.add(_story(first, form_token=token, title="Other"))
    with pytest.raises(IntegrityError):
        db.session.commit()


@pytest.mark.parametrize("table", ["projects", "users"])
def test_deleting_what_a_story_belongs_to_is_restricted(make_user, make_project, table):
    project, creator = make_project(make_user()), make_user(email="creator@example.edu")
    db.session.add(_story(project, creator_user_id=creator.id))
    db.session.commit()
    row_id = project.id if table == "projects" else creator.id
    with pytest.raises(IntegrityError):
        db.session.execute(text(f"DELETE FROM {table} WHERE id = :id"), {"id": row_id})
        db.session.commit()


def _people_rows(project, user):
    now, owner_id = datetime.now(timezone.utc), project.owner_user_id
    return {
        "member": ProjectMember(project_id=project.id, user_id=user.id, added_by_user_id=owner_id),
        "invitation": ProjectInvitation(project_id=project.id, email="new@example.edu", invited_by_user_id=owner_id),
        "email": InvitationEmail(
            project_id=project.id, sender_user_id=owner_id, email="new@example.edu", claimed_at=now
        ),
    }


def test_people_rows_are_saved_with_defaults(make_user, make_project):
    project, user = make_project(make_user()), make_user(email="dev@example.edu")
    db.session.add_all(_people_rows(project, user).values())
    db.session.commit()
    assert db.session.query(ProjectMember).one().added_at is not None
    assert db.session.query(ProjectInvitation).one().created_at is not None


@pytest.mark.parametrize("kind", ["member", "invitation"])
def test_people_rows_are_unique_per_project(make_user, make_project, kind):
    owner, user = make_user(), make_user(email="dev@example.edu")
    first, second = make_project(owner, "First"), make_project(owner, "Second")
    db.session.add_all([_people_rows(first, user)[kind], _people_rows(second, user)[kind]])
    db.session.commit()
    duplicate = _people_rows(first, user)[kind]
    db.session.expunge_all()
    db.session.add(duplicate)
    with pytest.raises(IntegrityError):
        db.session.commit()


@pytest.mark.parametrize(
    "kind,field",
    [
        ("member", "added_by_user_id"),
        ("invitation", "project_id"), ("invitation", "email"), ("invitation", "invited_by_user_id"),
        ("email", "project_id"), ("email", "sender_user_id"), ("email", "email"), ("email", "claimed_at"),
    ],
)
def test_people_rows_need_every_field(make_user, make_project, kind, field):
    row = _people_rows(make_project(make_user()), make_user(email="dev@example.edu"))[kind]
    setattr(row, field, None)
    db.session.add(row)
    with pytest.raises(IntegrityError):
        db.session.commit()


def _delete(table, row_id):
    db.session.execute(text(f"DELETE FROM {table} WHERE id = :id"), {"id": row_id})
    db.session.commit()


def test_deleting_a_project_or_member_deletes_their_rows(make_user, make_project):
    project, user = make_project(make_user()), make_user(email="dev@example.edu")
    db.session.add_all(_people_rows(project, user).values())
    db.session.commit()
    project_id = project.id
    _delete("users", user.id)
    assert db.session.query(ProjectMember).count() == 0
    _delete("projects", project_id)
    assert db.session.query(ProjectInvitation).count() == db.session.query(InvitationEmail).count() == 0


@pytest.mark.parametrize("kind,field", [("member", "added_by_user_id"), ("invitation", "invited_by_user_id")])
def test_deleting_who_added_someone_is_restricted(make_user, make_project, kind, field):
    project, user = make_project(make_user()), make_user(email="dev@example.edu")
    helper = make_user(email="helper@example.edu")
    row = _people_rows(project, user)[kind]
    setattr(row, field, helper.id)
    db.session.add(row)
    db.session.commit()
    with pytest.raises(IntegrityError):
        _delete("users", helper.id)


def test_migration_matches_models(app):
    """Drift check: the migrated schema must match the models."""
    with db.engine.connect() as connection:
        diff = compare_metadata(MigrationContext.configure(connection), db.metadata)
    assert diff == []
