"""Routes for the auth Blueprint (contracts/http-routes.md). Thin: parse, call services, redirect."""

from __future__ import annotations

import logging

from flask import redirect, render_template, request, url_for

from app.auth import bp
from app.extensions import google_client
from app.guards import login_required
from app.messages import flash_message
from app.services.auth_service import LoginStatus, complete_login
from app.services.session_service import (
    SessionStatus,
    end_session,
    remember_project,
    remembered_project,
    start_session,
    validate_session,
)

logger = logging.getLogger(__name__)

FAILURE_MESSAGES = {
    LoginStatus.EMAIL_UNVERIFIED: "email_unverified",
    LoginStatus.EMAIL_CONFLICT: "login_failed",
    LoginStatus.DENIED_NO_ROLE: "no_role",
    LoginStatus.ERROR: "login_failed",
}


def _fail(message_key: str):
    project_id = remembered_project()
    end_session()  # never leave a partial or role-less session (FR-003)
    remember_project(project_id)  # still wanted if they try again
    flash_message(message_key)
    return redirect(url_for("auth.login"))


@bp.get("/login")
def login():
    if validate_session() is SessionStatus.VALID:
        return redirect(url_for("dashboard.index"))
    return render_template("auth/login.html")


@bp.get("/login/google")
def login_google():
    try:
        return google_client().authorize_redirect(url_for("auth.callback", _external=True))
    except Exception as exc:  # Google unreachable or misconfigured (spec: identity provider outage)
        logger.error("login_failed reason=google_unreachable error=%s", type(exc).__name__)
        return _fail("login_failed")


@bp.get("/auth/callback")
def callback():
    error = request.args.get("error")
    if error:
        if error == "access_denied":
            logger.info("login_cancelled reason=access_denied")
            return _fail("login_cancelled")
        logger.warning("login_failed reason=provider_error error=%s", error[:64])
        return _fail("login_failed")

    try:
        token = google_client().authorize_access_token()
    except Exception as exc:  # state mismatch, token exchange or validation failure, outage
        logger.warning("login_failed reason=token_exchange error=%s", type(exc).__name__)
        return _fail("login_failed")

    result = complete_login(token.get("userinfo") or {})
    if result.status is not LoginStatus.OK:
        return _fail(FAILURE_MESSAGES[result.status])

    project_id = remembered_project()
    start_session(result.user, result.roles)  # clears the session, so the project is used only once
    if project_id is not None:
        return redirect(url_for("projects.show", project_id=project_id))
    return redirect(url_for("dashboard.index"))


@bp.post("/logout")
@login_required
def logout():
    end_session()
    flash_message("logged_out")
    return redirect(url_for("auth.login"))
