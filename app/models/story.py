"""Story model (specs/003-add-stories/data-model.md: Story)."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    SmallInteger,
    String,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.mixins import CreatedAtUtcMixin
from app.models.project import Project
from app.models.user import User

TITLE_MAX = 200
DESCRIPTION_MAX = 5000
ALLOWED_POINTS = (1, 2, 3, 5, 8, 13, 21)


class Story(CreatedAtUtcMixin, db.Model):
    __tablename__ = "stories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False
    )
    creator_user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(TITLE_MAX), nullable=False)
    description: Mapped[str | None] = mapped_column(String(DESCRIPTION_MAX), nullable=True)
    points: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)  # None: not estimated
    # Identifies the form that created the story, so submitting it twice is harmless (research R2).
    form_token: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    project: Mapped[Project] = relationship(Project)
    creator: Mapped[User] = relationship(User)

    __table_args__ = (
        # Also the index for listing a project's stories (research R6).
        UniqueConstraint("project_id", "form_token"),
        CheckConstraint("title <> ''", name="title_not_empty"),
        CheckConstraint(f"points IN ({', '.join(map(str, ALLOWED_POINTS))})", name="points_allowed"),
    )

    def __repr__(self) -> str:
        return f"<Story {self.id}>"
