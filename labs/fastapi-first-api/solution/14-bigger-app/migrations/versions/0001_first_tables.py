"""first tables

Revision ID: 0001
Revises:
Create Date: 2026-11-20 09:00:00
"""
import sqlalchemy as sa
import sqlmodel
from alembic import op

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('item',
        sa.Column('title', sqlmodel.sql.sqltypes.AutoString(length=60), nullable=False),
        sa.Column('category', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('station', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('status', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_item_station', 'item', ['station'])
    op.create_index('ix_item_title', 'item', ['title'])
    op.create_table('report',
        sa.Column('title', sqlmodel.sql.sqltypes.AutoString(length=60), nullable=False),
        sa.Column('station', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('contact', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('status', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )


def downgrade() -> None:
    op.drop_table('report')
    op.drop_table('item')
