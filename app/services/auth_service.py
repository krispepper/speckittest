"""Login provisioning as one transaction (research R7; data-model.md "Login" flow).

complete_login() turns verified Google claims into a persisted user with roles, or a reason why
no session may be created.
"""

from __future__ import annotations

import enum
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone

from flask import current_app
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models import (
    ADMINISTRATOR,
    DEVELOPER,
    GRANTED_VIA_ADMIN_LIST,
    GRANTED_VIA_DEFAULT,
    GRANTED_VIA_LEAD_LIST,
    PROJECT_LEAD,
    Role,
    RoleAssignment,
    User,
)
from app.services.people_service import accept_invitations

logger = logging.getLogger(__name__)

DISPLAY_NAME_MAX = 255  # data-model.md User.display_name


class LoginStatus(enum.Enum):
    OK = "ok"
    EMAIL_UNVERIFIED = "email_unverified"
    EMAIL_CONFLICT = "email_conflict"
    DENIED_NO_ROLE = "denied_no_role"
    ERROR = "error"


@dataclass(frozen=True)
class LoginResult:
    status: LoginStatus
    user: User | None = None
    roles: tuple[Role, ...] = field(default_factory=tuple)


def parse_email_list(raw: str | None) -> frozenset[str]:
    """Parse an email-list variable (PROJECT_LEAD_EMAILS, ADMIN_EMAILS; FR-009/FR-011, R12).

    Comma-separated, trimmed, lowercased, empty entries dropped.
    """
    return frozenset(part.strip().lower() for part in (raw or "").split(",") if part.strip())


def _is_verified(claims: dict) -> bool:
    value = claims.get("email_verified")
    return value is True or (isinstance(value, str) and value.lower() == "true")


def _display_name(claims: dict, email: str) -> str:
    name = (claims.get("name") or "").strip() or email.split("@", 1)[0]
    return name[:DISPLAY_NAME_MAX]


def complete_login(claims: dict, now: datetime | None = None) -> LoginResult:
    """Create or refresh the user for verified Google ``claims`` and load their roles."""
    now = now or datetime.now(timezone.utc)
    sub = (claims.get("sub") or "").strip()
    email = (claims.get("email") or "").strip().lower()

    if not _is_verified(claims):
        logger.warning("login_denied reason=email_unverified sub=%s", sub or "-")
        return LoginResult(LoginStatus.EMAIL_UNVERIFIED)
    if not sub or not email:
        logger.error("login_failed reason=missing_claims sub=%s", sub or "-")
        return LoginResult(LoginStatus.ERROR)

    # Configured lists only ever add roles; nothing is revoked here (FR-009, FR-011).
    list_roles = (
        (PROJECT_LEAD, GRANTED_VIA_LEAD_LIST, current_app.config.get("PROJECT_LEAD_EMAILS")),
        (ADMINISTRATOR, GRANTED_VIA_ADMIN_LIST, current_app.config.get("ADMIN_EMAILS")),
    )

    try:
        conflict = db.session.scalar(
            select(User.id).where(User.email == email, User.google_sub != sub)
        )
        if conflict is not None:
            db.session.rollback()
            logger.warning("login_failed reason=email_conflict sub=%s", sub)
            return LoginResult(LoginStatus.EMAIL_CONFLICT)

        user = db.session.scalar(select(User).where(User.google_sub == sub))
        if user is None:
            user = User(
                google_sub=sub,
                email=email,
                display_name=_display_name(claims, email),
                created_by_user_id=None,  # self sign-up
                last_login_at=now,
            )
            db.session.add(user)
            db.session.flush()
            db.session.add(
                RoleAssignment(user_id=user.id, role=DEVELOPER, granted_via=GRANTED_VIA_DEFAULT)
            )
        else:
            user.email = email
            user.display_name = _display_name(claims, email)
            user.last_login_at = now

        for role_key, granted_via, raw_list in list_roles:
            if email in parse_email_list(raw_list) and (
                db.session.get(RoleAssignment, (user.id, role_key)) is None
            ):
                db.session.add(
                    RoleAssignment(user_id=user.id, role=role_key, granted_via=granted_via)
                )

        db.session.flush()
        joined = accept_invitations(user)
        roles = tuple(
            db.session.scalars(
                select(Role)
                .join(RoleAssignment, RoleAssignment.role == Role.name)
                .where(RoleAssignment.user_id == user.id)
                .order_by(Role.name)
            ).unique()
        )
        db.session.commit()
    except SQLAlchemyError as exc:
        db.session.rollback()
        logger.error("login_failed reason=database_error error=%s sub=%s", type(exc).__name__, sub)
        return LoginResult(LoginStatus.ERROR)

    if not roles:
        logger.warning("login_denied reason=no_role user=%s", user.id)
        return LoginResult(LoginStatus.DENIED_NO_ROLE, user=user)

    for project_id in joined:
        logger.info("invitation_accepted user=%s project=%s", user.id, project_id)
    logger.info("login_ok user=%s roles=%s", user.id, ",".join(r.name for r in roles))
    return LoginResult(LoginStatus.OK, user=user, roles=roles)
