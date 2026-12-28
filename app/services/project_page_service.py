"""Everything the project page shows, for every Blueprint that renders it (004 research R8)."""

from __future__ import annotations

from dataclasses import dataclass

from app.models import Project, ProjectInvitation, Story
from app.services.people_service import list_developers, list_pending
from app.services.project_service import get_visible_project
from app.services.story_service import list_project_stories


@dataclass(frozen=True)
class Developer:
    user_id: int
    display_name: str
    email: str | None  # only for the owner


@dataclass(frozen=True)
class ProjectPage:
    project: Project
    stories: list[Story]
    developers: list[Developer]
    is_owner: bool
    pending: list[ProjectInvitation]  # empty unless the viewer is the owner


def load(user_id: int, project_id: int) -> ProjectPage | None:
    """The page as ``user_id`` may see it, or None when they can't see the project."""
    project = get_visible_project(user_id, project_id)
    if project is None:
        return None
    is_owner = project.owner_user_id == user_id
    return ProjectPage(
        project=project,
        stories=list_project_stories(project_id),
        developers=[
            Developer(row.user_id, row.display_name, row.email if is_owner else None)
            for row in list_developers(project_id)
        ],
        is_owner=is_owner,
        pending=list_pending(project_id) if is_owner else [],
    )
