"""Migration and constraint checks on real Postgres (T045).

Run with:  TEST_DATABASE_URL=postgresql+psycopg://... pytest -m integration --no-cov
Uses a disposable database: the schema is created by the migration and dropped afterwards.
"""

from __future__ import annotations

import os
import threading
import uuid
from datetime import datetime, timezone

import pytest
from flask import current_app
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from flask_migrate import downgrade, upgrade
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app import create_app
from app.config import TestConfig, engine_options_for, normalize_database_url
from app.extensions import db
from app.services.project_service import CreateStatus, create_project, get_visible_project
from app.services.story_service import CreateStatus as StoryStatus
from app.services.story_service import create_story, get_project_story

pytestmark = pytest.mark.integration

DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "").strip()


@pytest.fixture
def pg():
    if not DATABASE_URL:
        pytest.skip("TEST_DATABASE_URL is not set")
    url = normalize_database_url(DATABASE_URL)

    class PostgresConfig(TestConfig):
        SQLALCHEMY_DATABASE_URI = url
        SQLALCHEMY_ENGINE_OPTIONS = engine_options_for(url)

    app = create_app(PostgresConfig)
    with app.app_context():
        downgrade(revision="base")  # start clean even if an earlier run was interrupted
        upgrade()
        yield db.session
        db.session.rollback()
        db.session.remove()
        downgrade(revision="base")


def _sql(session, statement, **params):
    return session.execute(text(statement), params)


def _add_user(session, sub, email):
    return _sql(
        session,
        "INSERT INTO users (google_sub, email, display_name, last_login_at) "
        "VALUES (:sub, :email, 'X', :now) RETURNING id",
        sub=sub, email=email, now=datetime.now(timezone.utc),
    ).scalar()


def _fails(session, statement, **params):
    with pytest.raises(IntegrityError):
        _sql(session, statement, **params)
        session.flush()
    session.rollback()


def test_seed_rows(pg):
    rows = _sql(pg, "SELECT name, display_label, created_by_user_id FROM roles ORDER BY name").all()
    assert rows == [
        ("admin", "Administrator", None),
        ("dev", "Developer", None),
        ("lead", "Project Lead", None),
    ]


def test_migration_matches_models(pg):
    with db.engine.connect() as connection:
        assert compare_metadata(MigrationContext.configure(connection), db.metadata) == []


def test_unique_columns(pg):
    _add_user(pg, "s1", "a@example.edu")
    pg.commit()
    _fails(pg, "INSERT INTO users (google_sub, email, display_name, last_login_at) VALUES ('s1', 'b@x.edu', 'X', now())")
    _fails(pg, "INSERT INTO users (google_sub, email, display_name, last_login_at) VALUES ('s2', 'a@example.edu', 'X', now())")
    _fails(pg, "INSERT INTO roles (name, display_label) VALUES ('other', 'Developer')")


def test_role_constraints(pg):
    user_id = _add_user(pg, "s1", "a@example.edu")
    _sql(pg, "INSERT INTO role_assignments (user_id, role, granted_via) VALUES (:u, 'dev', 'default')", u=user_id)
    pg.commit()
    _fails(pg, "INSERT INTO roles (name, display_label) VALUES ('Bad Name', 'Bad')")
    _fails(pg, "INSERT INTO role_assignments (user_id, role, granted_via) VALUES (:u, 'dev', 'default')", u=user_id)
    _fails(pg, "INSERT INTO role_assignments (user_id, role, granted_via) VALUES (:u, 'wizard', 'default')", u=user_id)
    _fails(pg, "INSERT INTO role_assignments (user_id, role, granted_via) VALUES (:u, 'lead', 'magic')", u=user_id)
    _fails(pg, "INSERT INTO role_assignments (user_id, role, granted_via) VALUES (:u, 'lead', :v)",
           u=user_id, v="config" + "_list")  # retired pre-FR-011 value
    _sql(pg, "INSERT INTO role_assignments (user_id, role, granted_via) VALUES (:u, 'admin', 'admin_list')", u=user_id)
    pg.commit()
    _fails(pg, "INSERT INTO role_assignments (user_id, role, granted_via, granted_by_user_id) "
               "VALUES (:u, 'lead', 'default', :u)", u=user_id)
    _fails(pg, "DELETE FROM roles WHERE name = 'dev'")


def test_on_delete_rules(pg):
    lead = _add_user(pg, "lead", "lead@example.edu")
    grantee = _add_user(pg, "g", "g@example.edu")
    _sql(pg, "INSERT INTO role_assignments (user_id, role, granted_via) VALUES (:u, 'lead', 'lead_list')", u=lead)
    _sql(pg, "INSERT INTO role_assignments (user_id, role, granted_via, granted_by_user_id) "
             "VALUES (:g, 'lead', 'granted', :l)", g=grantee, l=lead)
    _sql(pg, "INSERT INTO roles (name, display_label, created_by_user_id) VALUES ('mentor', 'Mentor', :l)", l=lead)
    _sql(pg, "UPDATE users SET created_by_user_id = :l WHERE id = :g", l=lead, g=grantee)
    pg.commit()

    _sql(pg, "DELETE FROM users WHERE id = :l", l=lead)
    pg.commit()

    assert _sql(pg, "SELECT count(*) FROM role_assignments WHERE user_id = :l", l=lead).scalar() == 0
    assert _sql(pg, "SELECT granted_by_user_id FROM role_assignments WHERE user_id = :g", g=grantee).scalar() is None
    assert _sql(pg, "SELECT created_by_user_id FROM roles WHERE name = 'mentor'").scalar() is None
    assert _sql(pg, "SELECT created_by_user_id FROM users WHERE id = :g", g=grantee).scalar() is None


# --- 002 Create Project ------------------------------------------------------------------------

INSERT_PROJECT = (
    "INSERT INTO projects (owner_user_id, name, name_key, sprint_length_weeks) "
    "VALUES (:owner, :name, :key, :weeks)"
)


def test_project_constraints(pg):
    first, second = _add_user(pg, "s1", "a@example.edu"), _add_user(pg, "s2", "b@example.edu")
    valid = {"owner": first, "name": "Board", "key": "board", "weeks": 2}
    _sql(pg, INSERT_PROJECT, **valid)
    _sql(pg, INSERT_PROJECT, **{**valid, "owner": second})  # another owner may reuse the name
    pg.commit()
    _fails(pg, INSERT_PROJECT, **{**valid, "name": "BOARD"})
    for bad in ({"name": ""}, {"weeks": 0}, {"weeks": 53}, {"weeks": None}, {"owner": None}, {"owner": 999999}):
        _fails(pg, INSERT_PROJECT, **{**valid, "key": "other", **bad})
    _fails(pg, "DELETE FROM users WHERE id = :u", u=first)


def test_longest_names_fit(pg):
    owner = _add_user(pg, "s1", "a@example.edu")
    pg.commit()
    # Each of these characters becomes three in the comparison key.
    result = create_project(owner, "\u0390" * 100, "x" * 1000, "52")
    assert result.status is CreateStatus.CREATED
    project = get_visible_project(owner, result.project_id)
    assert len(project.name) == 100 and project.created_at_utc.utcoffset().total_seconds() == 0


def test_simultaneous_submissions_create_one_project(pg):
    owner = _add_user(pg, "s1", "a@example.edu")
    pg.commit()
    app, barrier, results = current_app._get_current_object(), threading.Barrier(8), []

    def submit():
        with app.app_context():
            barrier.wait()
            results.append(create_project(owner, "Same name", "", "2"))

    threads = [threading.Thread(target=submit) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    created = [r for r in results if r.status is CreateStatus.CREATED]
    assert len(results) == 8 and len(created) == 1
    others = [r for r in results if r is not created[0]]
    assert all(r.errors == {"name": "project_name_taken"} for r in others)
    assert {r.existing_project_id for r in others} == {created[0].project_id}
    assert _sql(pg, "SELECT count(*) FROM projects").scalar() == 1


# --- 003 Add Stories ---------------------------------------------------------------------------

INSERT_STORY = (
    "INSERT INTO stories (project_id, creator_user_id, title, points, form_token) "
    "VALUES (:project, :creator, :title, :points, :token)"
)


def _add_project(session, owner, name="Board"):
    return _sql(session, INSERT_PROJECT + " RETURNING id", owner=owner, name=name, key=name.lower(), weeks=2).scalar()


def test_story_constraints(pg):
    owner, creator = _add_user(pg, "s1", "a@example.edu"), _add_user(pg, "s2", "b@example.edu")
    first, second = _add_project(pg, owner, "First"), _add_project(pg, owner, "Second")
    valid = {"project": first, "creator": creator, "title": "Log in", "points": None, "token": uuid.uuid4()}
    _sql(pg, INSERT_STORY, **valid)
    _sql(pg, INSERT_STORY, **{**valid, "project": second})  # tokens are only unique within a project
    for points in (1, 2, 3, 5, 8, 13, 21):
        _sql(pg, INSERT_STORY, **{**valid, "points": points, "token": uuid.uuid4()})
    pg.commit()
    _fails(pg, INSERT_STORY, **{**valid, "title": "Other"})
    for bad in (
        {"title": ""}, {"title": None}, {"points": 0}, {"points": 4}, {"points": 22}, {"token": None},
        {"project": None}, {"project": 999999}, {"creator": None}, {"creator": 999999},
    ):
        _fails(pg, INSERT_STORY, **{**valid, "token": uuid.uuid4(), **bad})
    _fails(pg, "DELETE FROM projects WHERE id = :p", p=first)
    _fails(pg, "DELETE FROM users WHERE id = :u", u=creator)


def test_longest_story_fits(pg):
    owner = _add_user(pg, "s1", "a@example.edu")
    project = _add_project(pg, owner)
    pg.commit()
    result = create_story(owner, project, uuid.uuid4(), "\u0390" * 200, "\U0001f600" * 5000, "21")
    assert result.status is StoryStatus.CREATED
    story = get_project_story(owner, project, result.story_id)
    assert (len(story.title), len(story.description), story.points) == (200, 5000, 21)


def test_simultaneous_submissions_create_one_story(pg):
    owner = _add_user(pg, "s1", "a@example.edu")
    project, token = _add_project(pg, owner), uuid.uuid4()
    pg.commit()
    app, barrier, results = current_app._get_current_object(), threading.Barrier(8), []

    def submit():
        with app.app_context():
            barrier.wait()
            results.append(create_story(owner, project, token, "Same story", "", "3"))

    threads = [threading.Thread(target=submit) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert [r.status for r in results] == [StoryStatus.CREATED] * 8
    assert len({r.story_id for r in results}) == 1
    assert _sql(pg, "SELECT count(*) FROM stories").scalar() == 1
