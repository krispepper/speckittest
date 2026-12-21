"""Granting the Project Lead role (FR-010; data-model.md "Granting Project Lead")."""

from __future__ import annotations

import enum
import logging
from dataclasses import dataclass

from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models import GRANTED_VIA_GRANTED, PROJECT_LEAD, RoleAssignment, User

logger = logging.getLogger(__name__)

MAX_EMAIL_LENGTH = 320


class GrantStatus(enum.Enum):
    GRANTED = "granted"
    INVALID_EMAIL = "invalid_email"
    UNKNOWN_USER = "unknown_user"
    ALREADY_HAS_ROLE = "already_has_role"
    FAILED = "failed"


@dataclass(frozen=True)
class GrantResult:
    status: GrantStatus
    user: User | None = None


def normalize_email(email: str | None) -> str:
    return (email or "").strip().lower()


def is_plausible_email(email: str) -> bool:
    if not email or len(email) > MAX_EMAIL_LENGTH or any(c.isspace() for c in email):
        return False
    if email.count("@") != 1:
        return False
    local, domain = email.split("@")
    return bool(local) and "." in domain and not domain.startswith(".") and not domain.endswith(".")


def grant_project_lead(granter_id: int, email: str) -> GrantResult:
    """Grant Project Lead to the registered user with ``email``."""
    normalized = normalize_email(email)
    if not is_plausible_email(normalized):
        return GrantResult(GrantStatus.INVALID_EMAIL)

    try:
        target = db.session.query(User).filter_by(email=normalized).one_or_none()
        if target is None:
            return GrantResult(GrantStatus.UNKNOWN_USER)
        existing = db.session.get(RoleAssignment, (target.id, PROJECT_LEAD))
        if existing is not None:
            return GrantResult(GrantStatus.ALREADY_HAS_ROLE, target)
        db.session.add(
            RoleAssignment(
                user_id=target.id,
                role=PROJECT_LEAD,
                granted_via=GRANTED_VIA_GRANTED,
                granted_by_user_id=granter_id,
            )
        )
        db.session.commit()
    except SQLAlchemyError as exc:
        db.session.rollback()
        logger.error("grant_failed granter=%s error=%s", granter_id, type(exc).__name__)
        return GrantResult(GrantStatus.FAILED)

    logger.info("role_granted granter=%s grantee=%s", granter_id, target.id)
    return GrantResult(GrantStatus.GRANTED, target)
