"""Creating and finding stories (specs/003-add-stories/data-model.md)."""

from __future__ import annotations

import enum
import logging
import uuid
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import joinedload, load_only

from app.extensions import db
from app.models import Story
from app.models.story import ALLOWED_POINTS, DESCRIPTION_MAX, TITLE_MAX
from app.services.project_service import get_visible_project

logger = logging.getLogger(__name__)

# Matching the text exactly also rejects "05", "+5" and non-Latin digits, which int() accepts.
_POINTS_BY_TEXT = {str(points): points for points in ALLOWED_POINTS}
POINTS_CHOICES = tuple(_POINTS_BY_TEXT)  # for the form


class CreateStatus(enum.Enum):
    CREATED = "created"  # also when the same story was already saved from this form
    INVALID = "invalid"
    FORM_REUSED = "form_reused"  # this form already created a different story
    NOT_FOUND = "not_found"
    FAILED = "failed"


@dataclass(frozen=True)
class CreateResult:
    status: CreateStatus
    story_id: int | None = None
    errors: dict[str, str] = field(default_factory=dict)  # field name -> message key


def _find_by_form(project_id: int, form_token: uuid.UUID) -> Story | None:
    return db.session.scalar(
        select(Story).where(Story.project_id == project_id, Story.form_token == form_token)
    )


def _repeated(existing: Story, content: dict) -> CreateResult:
    """The form was already used: a double submission, or a different story typed into an old form (R2)."""
    if all(getattr(existing, name) == value for name, value in content.items()):
        return CreateResult(CreateStatus.CREATED, story_id=existing.id)
    return CreateResult(CreateStatus.FORM_REUSED)


def _failed(user_id: int, project_id: int, exc: SQLAlchemyError) -> CreateResult:
    db.session.rollback()
    logger.error(
        "story_create_failed user=%s project=%s error=%s", user_id, project_id, type(exc).__name__
    )
    return CreateResult(CreateStatus.FAILED)


def create_story(
    user_id: int,
    project_id: int,
    form_token: uuid.UUID,
    title: str | None,
    description: str | None,
    points: str | None,
) -> CreateResult:
    """Validate the raw form values and save a story created by ``user_id``."""
    title = (title or "").strip()
    description = (description or "").replace("\r\n", "\n").strip()
    points = (points or "").strip()

    errors: dict[str, str] = {}
    if not title:
        errors["title"] = "story_title_required"
    elif len(title) > TITLE_MAX:
        errors["title"] = "story_title_too_long"
    if len(description) > DESCRIPTION_MAX:
        errors["description"] = "story_description_too_long"
    if points and points not in _POINTS_BY_TEXT:
        errors["points"] = "story_points_invalid"

    content = {
        "title": title,
        "description": description or None,
        "points": _POINTS_BY_TEXT.get(points),
    }
    try:
        # Everyone who can see a project, its owner or a developer on it, may add stories. That stops being true once
        # Administrators can see every project: creating will then need its own check (research R3).
        if get_visible_project(user_id, project_id) is None:
            return CreateResult(CreateStatus.NOT_FOUND)
        if errors:
            return CreateResult(CreateStatus.INVALID, errors=errors)
        existing = _find_by_form(project_id, form_token)
        if existing is not None:
            return _repeated(existing, content)

        story = Story(
            project_id=project_id, creator_user_id=user_id, form_token=form_token, **content
        )
        db.session.add(story)
        db.session.flush()
        story_id = story.id
        db.session.commit()
    except IntegrityError as exc:
        # The same form may have been saved since the check, e.g. by a double submission.
        db.session.rollback()
        try:
            existing = _find_by_form(project_id, form_token)
        except SQLAlchemyError as lookup_exc:
            return _failed(user_id, project_id, lookup_exc)
        return _failed(user_id, project_id, exc) if existing is None else _repeated(existing, content)
    except SQLAlchemyError as exc:
        return _failed(user_id, project_id, exc)

    logger.info("story_created user=%s project=%s story=%s", user_id, project_id, story_id)
    return CreateResult(CreateStatus.CREATED, story_id=story_id)


def list_project_stories(project_id: int) -> list[Story]:
    """The project's stories, newest first, without descriptions (FR-010; research R6).

    The caller must already have checked that the user can see the project.
    """
    return list(
        db.session.scalars(
            select(Story)
            .options(load_only(Story.id, Story.title, Story.points))
            .where(Story.project_id == project_id)
            .order_by(Story.created_at.desc(), Story.id.desc())
        )
    )


def get_project_story(user_id: int, project_id: int, story_id: int) -> Story | None:
    """The story, or None when it isn't in this project or the user can't see the project (FR-012)."""
    if get_visible_project(user_id, project_id) is None:
        return None
    return db.session.scalar(
        select(Story)
        .options(joinedload(Story.creator), joinedload(Story.project))
        .where(Story.id == story_id, Story.project_id == project_id)
    )
