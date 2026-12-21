"""Route guards shared by all Blueprints (kept outside every Blueprint package).

Depends only on the session service and the role key constants.
"""

from __future__ import annotations

from functools import wraps

from flask import abort, redirect, url_for

from app.messages import flash_message
from app.services.session_service import (
    SessionStatus,
    current_roles,
    end_session,
    validate_session,
)


def login_required(view):
    """Allow only valid sessions (logged in, at least one role, within 7 days of login)."""

    @wraps(view)
    def wrapped(*args, **kwargs):
        status = validate_session()
        if status is SessionStatus.VALID:
            return view(*args, **kwargs)
        if status is SessionStatus.EXPIRED:
            end_session()
            flash_message("session_expired")
        elif status is SessionStatus.INVALID:
            end_session()
        return redirect(url_for("auth.login"))

    return wrapped


def role_required(role_key: str):
    """Allow only sessions holding ``role_key``; use after ``login_required``."""

    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if role_key not in current_roles():
                abort(403)
            return view(*args, **kwargs)

        return wrapped

    return decorator
