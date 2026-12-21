"""Role and RoleAssignment models (data-model.md: Role, Role Assignment; research R5)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db

# Keys of the roles that application logic depends on. Labels always come from the roles table.
DEVELOPER = "dev"  # default role for every new account (FR-004)
PROJECT_LEAD = "lead"
ADMINISTRATOR = "admin"

# How a role assignment was obtained (RoleAssignment.granted_via).
GRANTED_VIA_DEFAULT = "default"
GRANTED_VIA_LEAD_LIST = "lead_list"  # PROJECT_LEAD_EMAILS (FR-009)
GRANTED_VIA_ADMIN_LIST = "admin_list"  # ADMIN_EMAILS (FR-011)
GRANTED_VIA_GRANTED = "granted"
GRANTED_VIA_VALUES = (
    GRANTED_VIA_DEFAULT,
    GRANTED_VIA_LEAD_LIST,
    GRANTED_VIA_ADMIN_LIST,
    GRANTED_VIA_GRANTED,
)

# Role.name format: lowercase letters and underscores only. Regex syntax differs per database.
ROLE_NAME_CHECK_POSTGRES = "name ~ '^[a-z_]+$'"
ROLE_NAME_CHECK_SQLITE = "name <> '' AND name NOT GLOB '*[^a-z_]*'"


class Role(db.Model):
    __tablename__ = "roles"

    name: Mapped[str] = mapped_column(String(32), primary_key=True)
    display_label: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    created_by_user_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint(ROLE_NAME_CHECK_POSTGRES, name="name_format").ddl_if(dialect="postgresql"),
        CheckConstraint(ROLE_NAME_CHECK_SQLITE, name="name_format").ddl_if(dialect="sqlite"),
    )

    def __repr__(self) -> str:
        return f"<Role {self.name}>"


class RoleAssignment(db.Model):
    __tablename__ = "role_assignments"

    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    role: Mapped[str] = mapped_column(
        String(32), ForeignKey("roles.name", ondelete="RESTRICT"), primary_key=True
    )
    granted_via: Mapped[str] = mapped_column(String(16), nullable=False)
    granted_by_user_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    granted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    role_definition: Mapped[Role] = relationship(Role, lazy="joined")
    user = relationship("User", foreign_keys=[user_id], back_populates="role_assignments")

    __table_args__ = (
        CheckConstraint(
            "granted_via IN ('default', 'lead_list', 'admin_list', 'granted')",
            name="granted_via_valid"
        ),
        # granted_by_user_id may only be set for grants made through the grant screen. It can be
        # NULL on a 'granted' row once the granting user has been deleted (ON DELETE SET NULL).
        CheckConstraint(
            "granted_by_user_id IS NULL OR granted_via = 'granted'", name="granted_by_only_when_granted"
        ),
    )

    def __repr__(self) -> str:
        return f"<RoleAssignment user={self.user_id} role={self.role}>"
