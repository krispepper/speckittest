"""Inviting people to a project (specs/004-email-invites/data-model.md).

Inviting works in three steps (research R4): save the person and claim the email in one transaction, send
it with nothing locked, then release the claim if it certainly wasn't sent.
"""

from __future__ import annotations

import enum
import logging
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from flask import current_app
from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models import InvitationEmail, Project, ProjectInvitation, ProjectMember, User
from app.services.email_address import is_valid_email, normalize_email
from app.services.mail_service import SendResult, send
from app.services.project_service import get_visible_project

logger = logging.getLogger(__name__)

RESEND_WAIT = timedelta(seconds=60)
DAILY_WINDOW = timedelta(hours=24)
DAILY_LIMIT = 50


class PeopleStatus(enum.Enum):
    ADDED = "added"
    INVITED = "invited"
    INVALID = "invalid"  # see InviteResult.error
    CANCELLED = "cancelled"
    REMOVED = "removed"
    GONE = "gone"  # no longer pending, or not on the project
    NOT_FOUND = "not_found"
    FORBIDDEN = "forbidden"
    FAILED = "failed"


class EmailStatus(enum.Enum):
    SENT = "sent"
    NOT_SENT = "not_sent"
    TOO_SOON = "too_soon"
    DAILY_LIMIT = "daily_limit"


@dataclass(frozen=True)
class InviteResult:
    status: PeopleStatus
    email_status: EmailStatus | None = None
    error: str | None = None  # message key, with INVALID


@dataclass(frozen=True)
class _Email:
    """What is needed to send after the transaction, copied out of it."""

    claim_id: int
    to: str
    subject: str
    text: str


def _failed(user_id: int, project_id: int, exc: SQLAlchemyError) -> PeopleStatus:
    db.session.rollback()
    logger.error(
        "people_change_failed owner=%s project=%s error=%s", user_id, project_id, type(exc).__name__
    )
    return PeopleStatus.FAILED


def _owned_project(user_id: int, project_id: int) -> tuple[Project | None, PeopleStatus | None]:
    """The project, or why ``user_id`` may not change its people."""
    project = get_visible_project(user_id, project_id)
    if project is None:
        return None, PeopleStatus.NOT_FOUND
    if project.owner_user_id != user_id:
        return None, PeopleStatus.FORBIDDEN
    return project, None


def _lock(user_id: int) -> None:
    """Make an owner's changes wait for each other, so the limits hold (research R4).

    ``key_share`` keeps the lock from blocking logins that add members and so refer to this row. A full
    lock could deadlock with someone accepting an invitation.
    """
    db.session.execute(select(User.id).where(User.id == user_id).with_for_update(key_share=True))


# --- The email ---------------------------------------------------------------------------------

def _one_line(name: str) -> str:
    """Replace line breaks and control characters, which aren't allowed in a subject."""
    return " ".join("".join(" " if unicodedata.category(c) in ("Cc", "Zl", "Zp") else c for c in name).split())


def _compose(project: Project, email: str, has_account: bool) -> tuple[str, str]:
    owner, name = _one_line(project.owner.display_name), _one_line(project.name)
    link = f"{current_app.config['APP_BASE_URL']}/projects/{project.id}"
    if has_account:
        return (
            f"You've been added to {name} on Sprint Board",
            f'{owner} added you to the project "{name}" on Sprint Board.\n\nOpen the project:\n{link}\n',
        )
    return (
        f"{owner} invited you to {name} on Sprint Board",
        f'{owner} invited you to the project "{name}" on Sprint Board.\n\n'
        f"To join, open this link and sign in with a Google account that uses this address: {email}\n"
        f"{link}\n\n"
        "Signing in creates your account. If you weren't expecting this, you can ignore it.\n",
    )


def _claim(project: Project, email: str, has_account: bool) -> _Email | EmailStatus:
    """Reserve one email, or say which limit is reached (FR-008)."""
    now = datetime.now(timezone.utc)
    mine = InvitationEmail.sender_user_id == project.owner_user_id
    db.session.execute(delete(InvitationEmail).where(mine, InvitationEmail.claimed_at <= now - DAILY_WINDOW))
    last = db.session.scalar(
        select(func.count()).select_from(InvitationEmail).where(
            InvitationEmail.project_id == project.id,
            InvitationEmail.email == email,
            InvitationEmail.claimed_at > now - RESEND_WAIT,
        )
    )
    if last:
        return EmailStatus.TOO_SOON
    if db.session.scalar(select(func.count()).select_from(InvitationEmail).where(mine)) >= DAILY_LIMIT:
        return EmailStatus.DAILY_LIMIT
    claim = InvitationEmail(
        project_id=project.id, sender_user_id=project.owner_user_id, email=email, claimed_at=now
    )
    db.session.add(claim)
    db.session.flush()
    return _Email(claim.id, email, *_compose(project, email, has_account))


def _release(claim_id: int) -> None:
    """Forget an email that wasn't sent, so the owner can try again at once."""
    try:
        db.session.execute(delete(InvitationEmail).where(InvitationEmail.id == claim_id))
        db.session.commit()
    except SQLAlchemyError as exc:  # the owner just has to wait a minute
        db.session.rollback()
        logger.error("invite_email_release_failed error=%s", type(exc).__name__)


def _deliver(claim: _Email | EmailStatus, project_id: int) -> EmailStatus:
    if isinstance(claim, EmailStatus):
        return claim
    result = send(claim.to, claim.subject, claim.text, project_id)
    if result is SendResult.FAILED:
        _release(claim.claim_id)
    return EmailStatus.SENT if result is SendResult.SENT else EmailStatus.NOT_SENT


# --- Inviting ----------------------------------------------------------------------------------

def _delete_invitation(project_id: int, email: str) -> None:
    db.session.execute(
        delete(ProjectInvitation).where(
            ProjectInvitation.project_id == project_id, ProjectInvitation.email == email
        )
    )


def _is_member(project_id: int, user_id: int) -> bool:
    return db.session.get(ProjectMember, (project_id, user_id)) is not None


def _add_member(project: Project, user_id: int) -> None:
    db.session.add(
        ProjectMember(project_id=project.id, user_id=user_id, added_by_user_id=project.owner_user_id)
    )


def invite(owner_id: int, project_id: int, email: str | None) -> InviteResult:
    """Add the person if they have an account, otherwise leave a pending invitation, and email them."""
    email = normalize_email(email)
    try:
        project, refused = _owned_project(owner_id, project_id)
        if refused:
            return InviteResult(refused)
        if not is_valid_email(email):
            return InviteResult(PeopleStatus.INVALID, error="invite_email_invalid")
        if email == project.owner.email:
            return InviteResult(PeopleStatus.INVALID, error="invite_self")

        _lock(owner_id)
        user_id = db.session.scalar(select(User.id).where(User.email == email))
        if user_id is not None:
            if _is_member(project_id, user_id):
                db.session.rollback()
                return InviteResult(PeopleStatus.INVALID, error="invite_already_member")
            _delete_invitation(project_id, email)
            _add_member(project, user_id)
            status, event = PeopleStatus.ADDED, ("developer_added", "user", user_id)
        else:
            invitation_id = db.session.scalar(
                select(ProjectInvitation.id).where(
                    ProjectInvitation.project_id == project_id, ProjectInvitation.email == email
                )
            )
            event = None
            if invitation_id is None:
                invitation = ProjectInvitation(
                    project_id=project_id, email=email, invited_by_user_id=owner_id
                )
                db.session.add(invitation)
                db.session.flush()
                event = ("invitation_saved", "invitation", invitation.id)
            status = PeopleStatus.INVITED
        claim = _claim(project, email, has_account=user_id is not None)
        db.session.commit()
    except SQLAlchemyError as exc:
        return InviteResult(_failed(owner_id, project_id, exc))

    if event:
        logger.info("%s owner=%s project=%s %s=%s", event[0], owner_id, project_id, *event[1:])
    return InviteResult(status, _deliver(claim, project_id))


def resend(owner_id: int, project_id: int, invitation_id: int) -> InviteResult:
    """Email a pending invitation again."""
    try:
        project, refused = _owned_project(owner_id, project_id)
        if refused:
            return InviteResult(refused)
        _lock(owner_id)  # held through invite(), so a cancelled invitation can't come back
        email = db.session.scalar(
            select(ProjectInvitation.email).where(
                ProjectInvitation.id == invitation_id, ProjectInvitation.project_id == project_id
            )
        )
        if email is None:
            return InviteResult(PeopleStatus.GONE)
        user_id = db.session.scalar(select(User.id).where(User.email == email))
        if user_id is not None and (user_id == owner_id or _is_member(project_id, user_id)):
            _delete_invitation(project_id, email)
            db.session.commit()
            return InviteResult(PeopleStatus.GONE)
    except SQLAlchemyError as exc:
        return InviteResult(_failed(owner_id, project_id, exc))
    result = invite(owner_id, project_id, email)
    if result.status is PeopleStatus.INVALID:  # they joined a moment ago
        return InviteResult(PeopleStatus.GONE)
    return result


# --- Undoing -----------------------------------------------------------------------------------

def _undo(owner_id: int, project_id: int, statement, done: PeopleStatus) -> PeopleStatus:
    """Run one conditional delete for the owner, so competing requests can't both succeed."""
    try:
        _, refused = _owned_project(owner_id, project_id)
        if refused:
            return refused
        _lock(owner_id)
        deleted = db.session.execute(statement).rowcount
        db.session.commit()
    except SQLAlchemyError as exc:
        return _failed(owner_id, project_id, exc)
    return done if deleted else PeopleStatus.GONE


def cancel(owner_id: int, project_id: int, invitation_id: int) -> PeopleStatus:
    """Cancel a pending invitation."""
    statement = delete(ProjectInvitation).where(
        ProjectInvitation.id == invitation_id, ProjectInvitation.project_id == project_id
    )
    status = _undo(owner_id, project_id, statement, PeopleStatus.CANCELLED)
    if status is PeopleStatus.CANCELLED:
        logger.info(
            "invitation_cancelled owner=%s project=%s invitation=%s", owner_id, project_id, invitation_id
        )
    return status


def remove(owner_id: int, project_id: int, user_id: int) -> PeopleStatus:
    """Take a developer off the project. Their stories stay."""
    statement = delete(ProjectMember).where(
        ProjectMember.project_id == project_id, ProjectMember.user_id == user_id
    )
    status = _undo(owner_id, project_id, statement, PeopleStatus.REMOVED)
    if status is PeopleStatus.REMOVED:
        logger.info("developer_removed owner=%s project=%s user=%s", owner_id, project_id, user_id)
    return status


# --- Joining at login --------------------------------------------------------------------------

def accept_invitations(user: User) -> list[int]:
    """Put ``user`` on every project their address is invited to (FR-009). Returns the project IDs.

    Runs inside the login's transaction and never commits. Deleting first means that a cancellation and a
    login can't both get the same invitation (research R5).
    """
    accepted = db.session.execute(
        delete(ProjectInvitation)
        .where(ProjectInvitation.email == user.email)
        .returning(ProjectInvitation.project_id, ProjectInvitation.invited_by_user_id)
        .execution_options(synchronize_session=False)
    ).all()
    joined = []
    for project_id, invited_by in sorted(accepted):
        owner_id = db.session.scalar(select(Project.owner_user_id).where(Project.id == project_id))
        if owner_id != user.id and not _is_member(project_id, user.id):
            db.session.add(
                ProjectMember(project_id=project_id, user_id=user.id, added_by_user_id=invited_by)
            )
            joined.append(project_id)
    db.session.flush()
    return joined


def welcome(user_id: int, project_id: int) -> bool:
    """Whether to welcome this developer: True only the first time they open the project (FR-015)."""
    try:
        first_time = db.session.execute(
            update(ProjectMember)
            .where(
                ProjectMember.project_id == project_id,
                ProjectMember.user_id == user_id,
                ProjectMember.welcomed_at.is_(None),
            )
            .values(welcomed_at=datetime.now(timezone.utc))
        ).rowcount
        db.session.commit()
    except SQLAlchemyError as exc:  # not worth failing the page for
        db.session.rollback()
        logger.error("welcome_failed user=%s project=%s error=%s", user_id, project_id, type(exc).__name__)
        return False
    return bool(first_time)


# --- Lists -------------------------------------------------------------------------------------

def list_developers(project_id: int) -> list:
    """Rows of ``user_id``, ``display_name`` and ``email``, in name order.

    The caller must already have checked access, and must show emails only to the owner (FR-013).
    """
    return list(
        db.session.execute(
            select(User.id.label("user_id"), User.display_name, User.email)
            .join(ProjectMember, ProjectMember.user_id == User.id)
            .where(ProjectMember.project_id == project_id)
            .order_by(func.lower(User.display_name), User.id)
        )
    )


def list_pending(project_id: int) -> list[ProjectInvitation]:
    """Pending invitations, newest first. Only for the owner (FR-013)."""
    return list(
        db.session.scalars(
            select(ProjectInvitation)
            .where(ProjectInvitation.project_id == project_id)
            .order_by(ProjectInvitation.created_at.desc(), ProjectInvitation.id.desc())
        )
    )
