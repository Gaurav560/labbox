"""Jarvis on OpenAI Realtime, refined (specs/jarvis-realtime.md, section 11.1): each conversation records its model,
voice, why it ended, where its usage came from ("server": LabBox's own connection to the call; "browser": the page's
reports), and the ids of the replies already counted, so a reply is never counted twice. Additive only.

Revision ID: 0019
Revises: 0018
"""
import sqlalchemy as sa
from alembic import op

revision = "0019"
down_revision = "0018"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("jarvis_session", schema=None) as batch_op:
        batch_op.add_column(sa.Column("model", sa.String(), nullable=True))
        batch_op.add_column(sa.Column("voice", sa.String(), nullable=True))
        batch_op.add_column(sa.Column("end_reason", sa.String(), nullable=True))
        batch_op.add_column(sa.Column("usage_source", sa.String(), nullable=False, server_default="browser"))
        batch_op.add_column(sa.Column("response_ids", sa.String(), nullable=False, server_default=""))


def downgrade() -> None:
    raise NotImplementedError("Migrations are additive only; restore a backup instead of downgrading")
