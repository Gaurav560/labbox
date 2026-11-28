"""Jarvis leads the conversation (owner, 29 November): how much he speaks up by himself, per learner
(jarvis_preference.chattiness: quiet, normal or leading; leading by default). Additive only.

Revision ID: 0022
Revises: 0021
"""
import sqlalchemy as sa
from alembic import op

revision = "0022"
down_revision = "0021"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("jarvis_preference", schema=None) as batch_op:
        batch_op.add_column(sa.Column("chattiness", sa.String(), nullable=False, server_default="leading"))


def downgrade() -> None:
    raise NotImplementedError("Migrations are additive only; restore a backup instead of downgrading")
