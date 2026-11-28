"""Jarvis sees the learner's LabBox screen and terminal (owner, 29 November): a learner's switch for it, on by default
(jarvis_preference.screen). Additive only.

Revision ID: 0021
Revises: 0020
"""
import sqlalchemy as sa
from alembic import op

revision = "0021"
down_revision = "0020"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("jarvis_preference", schema=None) as batch_op:
        batch_op.add_column(sa.Column("screen", sa.Boolean(), nullable=False, server_default=sa.true()))


def downgrade() -> None:
    raise NotImplementedError("Migrations are additive only; restore a backup instead of downgrading")
