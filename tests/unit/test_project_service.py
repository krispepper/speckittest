import logging
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.extensions import db
from app.models import ADMINISTRATOR, Project
from app.services import project_service
from app.services.project_service import (
    CreateStatus,
    create_project,
    get_visible_project,
    list_visible_projects,
)


@pytest.fixture
def owner(make_user):
    return make_user(email="lead@example.edu")


def _create(owner, name="Sprint Board", description="", sprint_length="2"):
    return create_project(owner.id, name, description, sprint_length)


def _count():
    return db.session.query(Project).count()


# --- create_project ----------------------------------------------------------------------------

def test_valid_project_is_saved_trimmed(owner):
    result = _create(owner, "  Sprint Board ", "  Plan work\r\ntogether  ", " 2 ")
    assert result.status is CreateStatus.CREATED and result.errors == {}
    project = db.session.get(Project, result.project_id)
    assert (project.name, project.name_key) == ("Sprint Board", "sprint board")
    assert project.description == "Plan work\ntogether"
    assert project.sprint_length_weeks == 2
    assert project.owner_user_id == owner.id


@pytest.mark.parametrize("description", ["", "   ", "\r\n", None])
def test_empty_description_is_stored_as_null(owner, description):
    result = _create(owner, description=description)
    assert db.session.get(Project, result.project_id).description is None


@pytest.mark.parametrize(
    "fields",
    [
        {"name": "x"},
        {"name": "x" * 100},
        {"name": " " + "x" * 100 + " "},
        {"name": "ΐ" * 100},  # its comparison key is three times as long
        {"description": "x" * 1000},
        {"description": "x" * 499 + "\r\n" + "x" * 500},  # 1,000 once the line break counts as one
        {"sprint_length": "1"},
        {"sprint_length": "52"},
    ],
)
def test_values_at_the_limits_are_accepted(owner, fields):
    assert _create(owner, **fields).status is CreateStatus.CREATED


@pytest.mark.parametrize(
    "fields,errors",
    [
        ({"name": ""}, {"name": "project_name_required"}),
        ({"name": None}, {"name": "project_name_required"}),
        ({"name": "   "}, {"name": "project_name_required"}),
        ({"name": "x" * 101}, {"name": "project_name_too_long"}),
        ({"description": "x" * 1001}, {"description": "project_description_too_long"}),
    ],
)
def test_invalid_text_is_rejected(owner, fields, errors):
    result = _create(owner, **fields)
    assert result.status is CreateStatus.INVALID and result.errors == errors
    assert _count() == 0


@pytest.mark.parametrize(
    "value", ["", None, "0", "53", "-1", "1.5", "1_0", "+2", "abc", "٣", "²", "9" * 5000]
)
def test_invalid_sprint_length_is_rejected(owner, value):
    result = _create(owner, sprint_length=value)
    assert result.status is CreateStatus.INVALID
    assert result.errors == {"sprint_length_weeks": "project_sprint_length_invalid"}
    assert _count() == 0


def test_all_errors_are_returned_together(owner, make_project):
    assert _create(owner, "", "x" * 1001, "0").errors == {
        "name": "project_name_required",
        "description": "project_description_too_long",
        "sprint_length_weeks": "project_sprint_length_invalid",
    }
    make_project(owner)
    assert _create(owner, sprint_length="0").errors == {
        "name": "project_name_taken",
        "sprint_length_weeks": "project_sprint_length_invalid",
    }


@pytest.mark.parametrize("name", ["Sprint Board", "SPRINT board", "  sprint board  "])
def test_name_already_used_by_owner(owner, make_project, name):
    existing = make_project(owner, "Sprint Board")
    result = _create(owner, name)
    assert result.status is CreateStatus.INVALID
    assert result.errors == {"name": "project_name_taken"}
    assert result.existing_project_id == existing.id
    assert _count() == 1


def test_another_owner_may_use_the_same_name(owner, make_user, make_project):
    make_project(make_user(email="other@example.edu"), "Sprint Board")
    assert _create(owner, "Sprint Board").status is CreateStatus.CREATED


def test_duplicate_saved_between_check_and_insert(owner, make_project, monkeypatch):
    existing_id = make_project(owner, "Sprint Board").id
    real_find, calls = project_service._find_id_by_name, []

    def find_nothing_first(*args):
        calls.append(args)
        return None if len(calls) == 1 else real_find(*args)

    monkeypatch.setattr(project_service, "_find_id_by_name", find_nothing_first)
    result = _create(owner, "Sprint Board")
    assert result.errors == {"name": "project_name_taken"}
    assert result.existing_project_id == existing_id
    assert _count() == 1


def _boom(error):
    def raise_error(*args, **kwargs):
        raise error
    return raise_error


def test_database_error_fails_cleanly(owner, monkeypatch, caplog):
    monkeypatch.setattr(db.session, "commit", _boom(SQLAlchemyError("db down")))
    with caplog.at_level(logging.INFO, logger="app"):
        result = _create(owner, "Secret name", "Secret description")
    assert result.status is CreateStatus.FAILED and result.project_id is None
    assert _count() == 0
    assert "project_create_failed" in caplog.text
    assert "Secret" not in caplog.text


def test_integrity_error_that_is_not_a_duplicate_fails(owner, monkeypatch):
    monkeypatch.setattr(db.session, "commit", _boom(IntegrityError("x", {}, Exception())))
    assert _create(owner).status is CreateStatus.FAILED
    assert _count() == 0


def test_database_down_during_the_duplicate_lookup_fails(owner, monkeypatch):
    monkeypatch.setattr(project_service, "_find_id_by_name", _boom(SQLAlchemyError("db down")))
    assert _create(owner).status is CreateStatus.FAILED


def test_creation_is_logged_without_project_text(owner, caplog):
    with caplog.at_level(logging.INFO, logger="app"):
        result = _create(owner, "Secret name", "Secret description")
    assert f"project_created user={owner.id} project={result.project_id}" in caplog.text
    assert "Secret" not in caplog.text


# --- finding projects --------------------------------------------------------------------------

def test_owned_projects_are_newest_first(owner, make_user, make_project):
    now = datetime(2026, 12, 28, tzinfo=timezone.utc)
    middle = make_project(owner, "Middle", created_at=now)
    tied = make_project(owner, "Tied with middle", created_at=now)
    oldest = make_project(owner, "Oldest", created_at=now - timedelta(days=1))
    newest = make_project(owner, "Newest", created_at=now + timedelta(days=1))
    make_project(make_user(email="other@example.edu"), "Not mine")
    assert list_visible_projects(owner.id) == [newest, tied, middle, oldest]


def test_no_owned_projects(owner):
    assert list_visible_projects(owner.id) == []


def test_only_the_owner_can_see_a_project(owner, make_user, make_project):
    project = make_project(owner)
    assert get_visible_project(owner.id, project.id) == project
    assert get_visible_project(make_user(email="other@example.edu").id, project.id) is None
    assert get_visible_project(owner.id, project.id + 1) is None


def test_developers_on_a_project_can_see_it(owner, make_user, make_project, make_member, make_invitation):
    project, other = make_project(owner), make_project(owner, "Other")
    developer, elsewhere = make_user(email="dev@example.edu"), make_user(email="else@example.edu")
    admin, pending = make_user(email="a@example.edu", roles=(ADMINISTRATOR,)), make_user(email="p@example.edu")
    make_member(project, developer)
    make_member(other, elsewhere)
    make_invitation(project, pending.email)
    assert get_visible_project(developer.id, project.id) == project
    for user in (elsewhere, admin, pending):
        assert get_visible_project(user.id, project.id) is None


def test_owned_and_joined_projects_are_listed_together(owner, make_user, make_project, make_member):
    now, sam = datetime(2026, 12, 28, tzinfo=timezone.utc), make_user(email="sam@example.edu")
    joined_old = make_project(owner, "Joined old", created_at=now)
    mine = make_project(sam, "Mine", created_at=now + timedelta(hours=1))
    joined_new = make_project(owner, "Joined new", created_at=now + timedelta(hours=2))
    make_project(owner, "Not on this one")
    for project in (joined_old, joined_new):
        make_member(project, sam)
        make_member(project, make_user(email=f"{project.id}@example.edu"))  # must not repeat the project
    assert list_visible_projects(sam.id) == [joined_new, mine, joined_old]
