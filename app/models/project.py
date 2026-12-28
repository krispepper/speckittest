"""Project model (specs/002-create-project/data-model.md: Project)."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    SmallInteger,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.user import User

NAME_MAX = 100
NAME_KEY_MAX = 300  # casefold() can turn one character into three (research R2)
DESCRIPTION_MAX = 1000
SPRINT_LENGTH_MIN = 1
SPRINT_LENGTH_MAX = 52


class Project(db.Model):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(NAME_MAX), nullable=False)
    name_key: Mapped[str] = mapped_column(String(NAME_KEY_MAX), nullable=False)  # comparison only
    description: Mapped[str | None] = mapped_column(String(DESCRIPTION_MAX), nullable=True)
    sprint_length_weeks: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    owner: Mapped[User] = relationship(User)

    __table_args__ = (
        # Also the index for listing an owner's projects (research R9).
        UniqueConstraint("owner_user_id", "name_key"),
        CheckConstraint("name <> ''", name="name_not_empty"),
        CheckConstraint(
            f"sprint_length_weeks BETWEEN {SPRINT_LENGTH_MIN} AND {SPRINT_LENGTH_MAX}",
            name="sprint_length_range",
        ),
    )

    @property
    def created_at_utc(self) -> datetime:
        """``created_at`` in UTC. SQLite returns it without a time zone, already in UTC."""
        if self.created_at.tzinfo is None:
            return self.created_at.replace(tzinfo=timezone.utc)
        return self.created_at.astimezone(timezone.utc)

    def __repr__(self) -> str:
        return f"<Project {self.id}>"
