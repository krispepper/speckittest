"""Creating and finding projects (specs/002-create-project/data-model.md)."""

from __future__ import annotations

import enum
import logging
import re
from dataclasses import dataclass, field

from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import joinedload

from app.extensions import db
from app.models import Project, ProjectMember
from app.models.project import DESCRIPTION_MAX, NAME_MAX, SPRINT_LENGTH_MAX, SPRINT_LENGTH_MIN

logger = logging.getLogger(__name__)

# int() alone would also accept "1_0", "+2" and non-Latin digits (research R5).
_WHOLE_NUMBER = re.compile(r"[0-9]{1,4}")


class CreateStatus(enum.Enum):
    CREATED = "created"
    INVALID = "invalid"
    FAILED = "failed"


@dataclass(frozen=True)
class CreateResult:
    status: CreateStatus
    project_id: int | None = None
    errors: dict[str, str] = field(default_factory=dict)  # field name -> message key
    existing_project_id: int | None = None  # set only with project_name_taken


def _name_key(name: str) -> str:
    return name.casefold()


def _parse_sprint_length(raw: str | None) -> int | None:
    text = (raw or "").strip()
    if not _WHOLE_NUMBER.fullmatch(text):
        return None
    weeks = int(text)
    return weeks if SPRINT_LENGTH_MIN <= weeks <= SPRINT_LENGTH_MAX else None


def _find_id_by_name(owner_id: int, name_key: str) -> int | None:
    return db.session.scalar(
        select(Project.id).where(Project.owner_user_id == owner_id, Project.name_key == name_key)
    )


def _failed(owner_id: int, exc: SQLAlchemyError) -> CreateResult:
    db.session.rollback()
    logger.error("project_create_failed user=%s error=%s", owner_id, type(exc).__name__)
    return CreateResult(CreateStatus.FAILED)


def _name_taken(existing_id: int, errors: dict[str, str]) -> CreateResult:
    return CreateResult(
        CreateStatus.INVALID,
        errors={"name": "project_name_taken", **errors},
        existing_project_id=existing_id,
    )


def create_project(
    owner_id: int, name: str | None, description: str | None, sprint_length: str | None
) -> CreateResult:
    """Validate the raw form values and save a project owned by ``owner_id``."""
    name = (name or "").strip()
    description = (description or "").replace("\r\n", "\n").strip()
    weeks = _parse_sprint_length(sprint_length)

    errors: dict[str, str] = {}
    if not name:
        errors["name"] = "project_name_required"
    elif len(name) > NAME_MAX:
        errors["name"] = "project_name_too_long"
    if len(description) > DESCRIPTION_MAX:
        errors["description"] = "project_description_too_long"
    if weeks is None:
        errors["sprint_length_weeks"] = "project_sprint_length_invalid"
    if "name" in errors:
        return CreateResult(CreateStatus.INVALID, errors=errors)

    name_key = _name_key(name)
    try:
        existing_id = _find_id_by_name(owner_id, name_key)
        if existing_id is not None:
            return _name_taken(existing_id, errors)
        if errors:
            return CreateResult(CreateStatus.INVALID, errors=errors)

        project = Project(
            owner_user_id=owner_id,
            name=name,
            name_key=name_key,
            description=description or None,
            sprint_length_weeks=weeks,
        )
        db.session.add(project)
        db.session.flush()
        project_id = project.id
        db.session.commit()
    except IntegrityError as exc:
        # The same name may have been saved since the check, e.g. by a double submission (R3).
        db.session.rollback()
        try:
            existing_id = _find_id_by_name(owner_id, name_key)
        except SQLAlchemyError as lookup_exc:
            return _failed(owner_id, lookup_exc)
        return _failed(owner_id, exc) if existing_id is None else _name_taken(existing_id, {})
    except SQLAlchemyError as exc:
        return _failed(owner_id, exc)

    logger.info("project_created user=%s project=%s", owner_id, project_id)
    return CreateResult(CreateStatus.CREATED, project_id=project_id)


def list_visible_projects(user_id: int) -> list[Project]:
    """Every project ``user_id`` owns or is on, newest first, each once (004 FR-012)."""
    return list(
        db.session.scalars(
            select(Project)
            .where(_visible_to(user_id))
            .order_by(Project.created_at.desc(), Project.id.desc())
        )
    )


def _visible_to(user_id: int):
    """The condition for projects ``user_id`` may see: the ones they own or are on as a developer."""
    joined = select(ProjectMember.project_id).where(ProjectMember.user_id == user_id)
    return or_(Project.owner_user_id == user_id, Project.id.in_(joined))


def get_visible_project(user_id: int, project_id: int) -> Project | None:
    """The project, or None when it doesn't exist or ``user_id`` may not see it.

    Administrators can't see every project yet; that access belongs here later.
    """
    return db.session.scalar(
        select(Project)
        .options(joinedload(Project.owner))
        .where(Project.id == project_id, _visible_to(user_id))
    )
