"""Session handling: start, validate (fixed 7-day lifetime, roles required) and end sessions.

Session keys are defined in data-model.md "Session data" (research R3).
"""

from __future__ import annotations

import enum
from collections.abc import Iterable
from datetime import datetime, timezone

from flask import session

from app.config import SESSION_LIFETIME

SESSION_KEYS = ("user_id", "display_name", "roles", "role_labels", "login_at")


class SessionStatus(enum.Enum):
    VALID = "valid"
    ANONYMOUS = "anonymous"
    EXPIRED = "expired"
    INVALID = "invalid"


def _now(now: datetime | None) -> datetime:
    return now if now is not None else datetime.now(timezone.utc)


def start_session(user, roles: Iterable, now: datetime | None = None) -> None:
    """Start a fresh session for ``user`` with the given Role rows (key + display label)."""
    by_name = {role.name: role.display_label for role in roles}
    names = sorted(by_name)
    session.clear()
    session["user_id"] = user.id
    session["display_name"] = user.display_name
    session["roles"] = names
    session["role_labels"] = [by_name[name] for name in names]
    session["login_at"] = int(_now(now).timestamp())
    session.permanent = True


def validate_session(now: datetime | None = None) -> SessionStatus:
    if "user_id" not in session:
        return SessionStatus.ANONYMOUS
    if any(key not in session for key in SESSION_KEYS):
        return SessionStatus.INVALID
    roles, labels, login_at = session["roles"], session["role_labels"], session["login_at"]
    if not isinstance(roles, list) or not roles or not isinstance(labels, list):
        return SessionStatus.INVALID
    if len(labels) != len(roles) or not isinstance(login_at, int):
        return SessionStatus.INVALID
    if _now(now).timestamp() >= login_at + SESSION_LIFETIME.total_seconds():
        return SessionStatus.EXPIRED
    return SessionStatus.VALID


def end_session() -> None:
    session.clear()


def current_user_id() -> int | None:
    return session.get("user_id")


def current_display_name() -> str | None:
    return session.get("display_name")


def current_roles() -> list[str]:
    return list(session.get("roles") or [])


def current_role_labels() -> list[str]:
    """Role display labels cached at login, each once, in role-key order."""
    seen: list[str] = []
    for label in session.get("role_labels") or []:
        if label not in seen:
            seen.append(label)
    return seen


# --- The project to open after login (004 research R6) -----------------------------------------

_NEXT_PROJECT = "next_project_id"


def remember_project(project_id: int | None) -> None:
    """Open this project after the next successful login. Kept outside SESSION_KEYS: no login needed."""
    if project_id is not None:
        session[_NEXT_PROJECT] = project_id


def remembered_project() -> int | None:
    return session.get(_NEXT_PROJECT)
