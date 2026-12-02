"""When Jarvis asked a learner how to address them ("Sir or Ma'am?", once; owner, 2 December). Additive only.

Revision ID: 0025
Revises: 0024
"""
import sqlalchemy as sa
from alembic import op

revision = "0025"
down_revision = "0024"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("jarvis_preference", sa.Column("address_asked_at", sa.DateTime(), nullable=True))


def downgrade() -> None:
    raise NotImplementedError("Migrations are additive only; restore a backup instead of downgrading")
