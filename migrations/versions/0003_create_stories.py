"""Create stories.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-28

Schema: specs/003-add-stories/data-model.md. Works on Postgres (production) and SQLite (unit tests).
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "stories",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("creator_user_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.String(length=5000), nullable=True),
        sa.Column("points", sa.SmallInteger(), nullable=True),
        sa.Column("form_token", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("title <> ''", name=op.f("ck_stories_title_not_empty")),
        sa.CheckConstraint("points IN (1, 2, 3, 5, 8, 13, 21)", name=op.f("ck_stories_points_allowed")),
        sa.ForeignKeyConstraint(
            ["project_id"], ["projects.id"],
            name=op.f("fk_stories_project_id_projects"), ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["creator_user_id"], ["users.id"],
            name=op.f("fk_stories_creator_user_id_users"), ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_stories")),
        sa.UniqueConstraint("project_id", "form_token", name=op.f("uq_stories_project_id")),
    )


def downgrade():
    op.drop_table("stories")
