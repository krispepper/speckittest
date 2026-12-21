"""User model (data-model.md: User)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.role import Role, RoleAssignment


class User(db.Model):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    google_sub: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    email: Mapped[str] = mapped_column(String(320), nullable=False, unique=True)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    created_by_user_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    last_login_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    role_assignments: Mapped[list[RoleAssignment]] = relationship(
        RoleAssignment,
        foreign_keys=[RoleAssignment.user_id],
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    @property
    def roles(self) -> list[Role]:
        """The user's roles, sorted by key, without duplicates."""
        by_name = {a.role_definition.name: a.role_definition for a in self.role_assignments}
        return [by_name[name] for name in sorted(by_name)]

    def __repr__(self) -> str:
        return f"<User {self.id} {self.email}>"
