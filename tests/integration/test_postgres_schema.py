"""Migration and constraint checks on real Postgres (T045).

Run with:  TEST_DATABASE_URL=postgresql+psycopg://... pytest -m integration --no-cov
Uses a disposable database: the schema is created by the migration and dropped afterwards.
"""

from __future__ import annotations

import os
from datetime import datetime, timezone

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from flask_migrate import downgrade, upgrade
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app import create_app
from app.config import TestConfig, engine_options_for, normalize_database_url
from app.extensions import db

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
