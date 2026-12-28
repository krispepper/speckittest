"""Shared fixtures: app with a migrated SQLite database, fake Google, user and session helpers."""

from __future__ import annotations

import base64
import json
import re
import socket
import uuid
from datetime import datetime, timezone
from email import message_from_bytes, policy

import pytest
import requests
from flask import redirect
from flask_migrate import downgrade, upgrade
from sqlalchemy import event

from app import create_app
from app.config import TestConfig
from app.extensions import GOOGLE_CLIENT_KEY, db
from app.models import (
    ADMINISTRATOR,
    DEVELOPER,
    GRANTED_VIA_ADMIN_LIST,
    GRANTED_VIA_DEFAULT,
    GRANTED_VIA_LEAD_LIST,
    PROJECT_LEAD,
    Project,
    ProjectInvitation,
    ProjectMember,
    Role,
    RoleAssignment,
    Story,
    User,
)

LOCAL_HOSTS = ("127.0.0.1", "::1", "localhost")


@pytest.fixture(autouse=True)
def no_internet(monkeypatch):
    """No test may reach Google or any other real service; only this machine is allowed."""
    real_connect = socket.socket.connect

    def connect(self, address):
        if isinstance(address, tuple) and address[0] not in LOCAL_HOSTS:
            raise AssertionError(f"test tried to connect to {address[0]}")
        return real_connect(self, address)

    monkeypatch.setattr(socket.socket, "connect", connect)


FAKE_ACCESS_TOKEN = "ya29.fake-access-token-SECRET"
FAKE_ID_TOKEN = "eyJhbGciOi.fake-id-token-SECRET"


def _enable_sqlite_foreign_keys(dbapi_connection, _record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def _build_app(config):
    app = create_app(config)
    with app.app_context():
        if db.engine.dialect.name == "sqlite":
            event.listen(db.engine, "connect", _enable_sqlite_foreign_keys)
            db.engine.dispose()  # make sure the next connection gets the PRAGMA
        upgrade()  # the real migration is the only source of the test schema
    return app


def _teardown_app(app):
    with app.app_context():
        db.session.remove()
        downgrade(revision="base")
        db.engine.dispose()


@pytest.fixture
def app():
    app = _build_app(TestConfig)
    with app.app_context():
        yield app
    _teardown_app(app)


class CsrfTestConfig(TestConfig):
    WTF_CSRF_ENABLED = True


@pytest.fixture
def csrf_app():
    app = _build_app(CsrfTestConfig)
    with app.app_context():
        yield app
    _teardown_app(app)


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def db_session(app):
    return db.session


def same_page(first, second) -> bool:
    """Whether two pages are identical apart from the CSRF token, which contains the time (005 research R4)."""
    token = re.compile(rb'name="csrf_token" value="[^"]*"')
    return token.sub(b"", first.data) == token.sub(b"", second.data)


class FakeGoogle:
    """Controls what the mocked Authlib Google client returns."""

    def __init__(self):
        self.userinfo = {
            "sub": "google-sub-1",
            "email": "Dev@Example.edu",
            "email_verified": True,
            "name": "Sam Developer",
        }
        self.redirect_error: Exception | None = None
        self.token_error: Exception | None = None
        self.redirect_uri: str | None = None

    def install(self, app, monkeypatch):
        client = app.extensions[GOOGLE_CLIENT_KEY]

        def authorize_redirect(redirect_uri=None, **kwargs):
            if self.redirect_error:
                raise self.redirect_error
            self.redirect_uri = redirect_uri
            return redirect("https://accounts.google.com/o/oauth2/v2/auth?fake=1")

        def authorize_access_token(**kwargs):
            if self.token_error:
                raise self.token_error
            return {
                "access_token": FAKE_ACCESS_TOKEN,
                "id_token": FAKE_ID_TOKEN,
                "userinfo": dict(self.userinfo),
            }

        monkeypatch.setattr(client, "authorize_redirect", authorize_redirect)
        monkeypatch.setattr(client, "authorize_access_token", authorize_access_token)


@pytest.fixture
def fake_google(app, monkeypatch):
    fake = FakeGoogle()
    fake.install(app, monkeypatch)
    return fake


_DEFAULT_GRANTED_VIA = {
    DEVELOPER: GRANTED_VIA_DEFAULT,
    PROJECT_LEAD: GRANTED_VIA_LEAD_LIST,
    ADMINISTRATOR: GRANTED_VIA_ADMIN_LIST,
}


@pytest.fixture
def make_user(app):
    counter = {"n": 0}

    def _make_user(email="user@example.edu", roles=(DEVELOPER,), sub=None, display_name=None):
        counter["n"] += 1
        user = User(
            google_sub=sub or f"sub-{counter['n']}",
            email=email.lower(),
            display_name=display_name or email.split("@")[0],
            last_login_at=datetime.now(timezone.utc),
        )
        db.session.add(user)
        db.session.flush()
        for role in roles:
            db.session.add(
                RoleAssignment(
                    user_id=user.id, role=role, granted_via=_DEFAULT_GRANTED_VIA.get(role, GRANTED_VIA_DEFAULT)
                )
            )
        db.session.commit()
        return user

    return _make_user


@pytest.fixture
def make_project(app):
    def _make_project(owner, name="Sprint Board", description=None, sprint_length_weeks=2, created_at=None):
        project = Project(
            owner_user_id=owner.id,
            name=name,
            name_key=name.casefold(),
            description=description,
            sprint_length_weeks=sprint_length_weeks,
        )
        if created_at is not None:
            project.created_at = created_at
        db.session.add(project)
        db.session.commit()
        return project

    return _make_project


@pytest.fixture
def make_member(app):
    def _make_member(project, user):
        db.session.add(
            ProjectMember(project_id=project.id, user_id=user.id, added_by_user_id=project.owner_user_id)
        )
        db.session.commit()

    return _make_member


@pytest.fixture
def make_invitation(app):
    def _make_invitation(project, email, created_at=None):
        invitation = ProjectInvitation(
            project_id=project.id, email=email, invited_by_user_id=project.owner_user_id
        )
        if created_at is not None:
            invitation.created_at = created_at
        db.session.add(invitation)
        db.session.commit()
        return invitation

    return _make_invitation


class FakeGmail:
    """Stands in for both Google requests made by mail_service."""

    SETTINGS = {
        "INVITE_EMAIL_ADDRESS": "board@example.com",
        "INVITE_GOOGLE_CLIENT_ID": "invite-client-id",
        "INVITE_GOOGLE_CLIENT_SECRET": "invite-client-SECRET",
        "INVITE_GOOGLE_REFRESH_TOKEN": "invite-refresh-SECRET",
        "APP_BASE_URL": "https://board.example.com",
    }
    ACCESS_TOKEN = "invite-access-SECRET"

    def __init__(self):
        self.requests = []  # (url, keyword arguments)
        self.messages = []  # parsed emails that Google accepted
        self.token_answer = (200, {"access_token": self.ACCESS_TOKEN})
        self.send_answer = (200, {"id": "1"})  # either answer may be an exception instead
        self.before_send = lambda: None

    def text(self, index=0):
        """An accepted email's text, with the line endings used in Python instead of in email."""
        return self.messages[index].get_content().replace("\r\n", "\n")

    def post(self, url, **kwargs):
        self.requests.append((url, kwargs))
        sending = "gmail" in url
        if sending:
            self.before_send()
        answer = self.send_answer if sending else self.token_answer
        if isinstance(answer, Exception):
            raise answer
        response = requests.Response()
        response.status_code = answer[0]
        response._content = answer[1] if isinstance(answer[1], bytes) else json.dumps(answer[1]).encode()
        if sending and answer[0] == 200:
            raw = base64.urlsafe_b64decode(kwargs["json"]["raw"])
            self.messages.append(message_from_bytes(raw, policy=policy.default))
        return response


@pytest.fixture
def fake_gmail(app, monkeypatch):
    from app.services import mail_service

    fake = FakeGmail()
    app.config.update(fake.SETTINGS)
    monkeypatch.setattr(mail_service.requests, "post", fake.post)
    return fake


@pytest.fixture
def make_story(app):
    def _make_story(project, title="Log in", description=None, points=None, creator=None, created_at=None):
        story = Story(
            project_id=project.id,
            creator_user_id=creator.id if creator else project.owner_user_id,
            title=title,
            description=description,
            points=points,
            form_token=uuid.uuid4(),
        )
        if created_at is not None:
            story.created_at = created_at
        db.session.add(story)
        db.session.commit()
        return story

    return _make_story


@pytest.fixture
def login_as(app):
    def _login_as(client, user, login_at=None, roles=None):
        role_keys = sorted(roles if roles is not None else [r.name for r in user.roles])
        labels = {r.name: r.display_label for r in db.session.query(Role).all()}
        with client.session_transaction() as sess:
            sess["user_id"] = user.id
            sess["display_name"] = user.display_name
            sess["roles"] = role_keys
            sess["role_labels"] = [labels.get(k, k) for k in role_keys]
            sess["login_at"] = int((login_at or datetime.now(timezone.utc)).timestamp())

    return _login_as
