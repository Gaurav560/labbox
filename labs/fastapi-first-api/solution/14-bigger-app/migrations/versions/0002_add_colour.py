"""add colour

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-25 11:00:00
"""
import sqlalchemy as sa
import sqlmodel
from alembic import op

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # The table has rows already, and the column may never be empty: the database puts this word into all of them.
    op.add_column('item', sa.Column('colour', sqlmodel.sql.sqltypes.AutoString(), nullable=False, server_default='not noted'))


def downgrade() -> None:
    op.drop_column('item', 'colour')
