"""Add project_members.welcomed_at.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-28

Schema: specs/004-email-invites/data-model.md. Works on Postgres (production) and SQLite (unit tests).
"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("project_members", sa.Column("welcomed_at", sa.DateTime(timezone=True), nullable=True))


def downgrade():
    with op.batch_alter_table("project_members") as batch:
        batch.drop_column("welcomed_at")
