"""Create projects.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-28

Schema: specs/002-create-project/data-model.md. Works on Postgres (production) and SQLite (unit tests).
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "projects",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("owner_user_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("name_key", sa.String(length=300), nullable=False),
        sa.Column("description", sa.String(length=1000), nullable=True),
        sa.Column("sprint_length_weeks", sa.SmallInteger(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("name <> ''", name=op.f("ck_projects_name_not_empty")),
        sa.CheckConstraint(
            "sprint_length_weeks BETWEEN 1 AND 52", name=op.f("ck_projects_sprint_length_range")
        ),
        sa.ForeignKeyConstraint(
            ["owner_user_id"], ["users.id"],
            name=op.f("fk_projects_owner_user_id_users"), ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_projects")),
        sa.UniqueConstraint("owner_user_id", "name_key", name=op.f("uq_projects_owner_user_id")),
    )


def downgrade():
    op.drop_table("projects")
