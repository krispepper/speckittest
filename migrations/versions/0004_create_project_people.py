"""Create project_members, project_invitations and invitation_emails.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-28

Schema: specs/004-email-invites/data-model.md. Works on Postgres (production) and SQLite (unit tests).
"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def _foreign_key(table, column, target, ondelete):
    return sa.ForeignKeyConstraint(
        [column], [f"{target}.id"], name=op.f(f"fk_{table}_{column}_{target}"), ondelete=ondelete
    )


def upgrade():
    op.create_table(
        "project_members",
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("added_by_user_id", sa.Integer(), nullable=False),
        sa.Column("added_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        _foreign_key("project_members", "project_id", "projects", "CASCADE"),
        _foreign_key("project_members", "user_id", "users", "CASCADE"),
        _foreign_key("project_members", "added_by_user_id", "users", "RESTRICT"),
        sa.PrimaryKeyConstraint("project_id", "user_id", name=op.f("pk_project_members")),
    )
    op.create_index(op.f("ix_project_members_user_id"), "project_members", ["user_id"])

    op.create_table(
        "project_invitations",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("invited_by_user_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        _foreign_key("project_invitations", "project_id", "projects", "CASCADE"),
        _foreign_key("project_invitations", "invited_by_user_id", "users", "RESTRICT"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_project_invitations")),
        sa.UniqueConstraint("project_id", "email", name=op.f("uq_project_invitations_project_id")),
    )
    op.create_index(op.f("ix_project_invitations_email"), "project_invitations", ["email"])

    op.create_table(
        "invitation_emails",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("sender_user_id", sa.Integer(), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("claimed_at", sa.DateTime(timezone=True), nullable=False),
        _foreign_key("invitation_emails", "project_id", "projects", "CASCADE"),
        _foreign_key("invitation_emails", "sender_user_id", "users", "CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_invitation_emails")),
    )
    op.create_index(op.f("ix_invitation_emails_sender_user_id"), "invitation_emails", ["sender_user_id"])


def downgrade():
    op.drop_table("invitation_emails")
    op.drop_table("project_invitations")
    op.drop_table("project_members")
