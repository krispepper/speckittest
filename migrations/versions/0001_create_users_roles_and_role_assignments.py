"""Create users, roles and role_assignments; seed the Developer, Project Lead and
Administrator roles.

Revision ID: 0001
Revises:
Create Date: 2026-12-14

Schema: specs/001-user-login/data-model.md. Works on Postgres (production) and SQLite (unit tests).
"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

ROLE_NAME_CHECK = {
    "postgresql": "name ~ '^[a-z_]+$'",
    "sqlite": "name <> '' AND name NOT GLOB '*[^a-z_]*'",
}

SEED_ROLES = [
    {"name": "dev", "display_label": "Developer"},
    {"name": "lead", "display_label": "Project Lead"},
    {"name": "admin", "display_label": "Administrator"},
]


def upgrade():
    dialect = op.get_bind().dialect.name

    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("google_sub", sa.String(length=255), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("display_name", sa.String(length=255), nullable=False),
        sa.Column("created_by_user_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"], ["users.id"],
            name=op.f("fk_users_created_by_user_id_users"), ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
        sa.UniqueConstraint("email", name=op.f("uq_users_email")),
        sa.UniqueConstraint("google_sub", name=op.f("uq_users_google_sub")),
    )

    role_checks = []
    if dialect in ROLE_NAME_CHECK:
        role_checks.append(sa.CheckConstraint(ROLE_NAME_CHECK[dialect], name=op.f("ck_roles_name_format")))
    roles = op.create_table(
        "roles",
        sa.Column("name", sa.String(length=32), nullable=False),
        sa.Column("display_label", sa.String(length=64), nullable=False),
        sa.Column("created_by_user_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        *role_checks,
        sa.ForeignKeyConstraint(
            ["created_by_user_id"], ["users.id"],
            name=op.f("fk_roles_created_by_user_id_users"), ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("name", name=op.f("pk_roles")),
        sa.UniqueConstraint("display_label", name=op.f("uq_roles_display_label")),
    )

    op.create_table(
        "role_assignments",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("granted_via", sa.String(length=16), nullable=False),
        sa.Column("granted_by_user_id", sa.Integer(), nullable=True),
        sa.Column("granted_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint(
            "granted_by_user_id IS NULL OR granted_via = 'granted'",
            name=op.f("ck_role_assignments_granted_by_only_when_granted"),
        ),
        sa.CheckConstraint(
            "granted_via IN ('default', 'lead_list', 'admin_list', 'granted')",
            name=op.f("ck_role_assignments_granted_via_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["granted_by_user_id"], ["users.id"],
            name=op.f("fk_role_assignments_granted_by_user_id_users"), ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["role"], ["roles.name"], name=op.f("fk_role_assignments_role_roles"), ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_role_assignments_user_id_users"), ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", "role", name=op.f("pk_role_assignments")),
    )

    # Seed data (data-model.md, Role "Seed data"); created_by_user_id stays NULL.
    op.bulk_insert(roles, SEED_ROLES)


def downgrade():
    op.drop_table("role_assignments")
    op.drop_table("roles")
    op.drop_table("users")
