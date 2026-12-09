"""Hackathons (owner, 9 December; app/hackathons.py): hackathon, hackathon_team, hackathon_entry. Additive only.

Revision ID: 0033
Revises: 0032
"""
import sqlalchemy as sa
from alembic import op

revision = "0033"
down_revision = "0032"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "hackathon",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("slug", sa.String(), nullable=False),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("description", sa.String(), nullable=False),
        sa.Column("lab_id", sa.String(), nullable=False),
        sa.Column("chapters_json", sa.String(), nullable=False),
        sa.Column("starts_at", sa.DateTime(), nullable=False),
        sa.Column("ends_at", sa.DateTime(), nullable=False),
        sa.Column("team_max", sa.Integer(), nullable=False),
        sa.Column("created_by", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("settled_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["created_by"], ["user.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_hackathon_slug", "hackathon", ["slug"], unique=True)
    op.create_index("ix_hackathon_starts_at", "hackathon", ["starts_at"])
    op.create_table(
        "hackathon_team",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("hackathon_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("code", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["hackathon_id"], ["hackathon.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_hackathon_team_hackathon_id", "hackathon_team", ["hackathon_id"])
    op.create_index("ix_hackathon_team_code", "hackathon_team", ["code"], unique=True)
    op.create_table(
        "hackathon_entry",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("hackathon_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("team_id", sa.Integer(), nullable=True),
        sa.Column("joined_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["hackathon_id"], ["hackathon.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"]),
        sa.ForeignKeyConstraint(["team_id"], ["hackathon_team.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("hackathon_id", "user_id"),
    )
    op.create_index("ix_hackathon_entry_hackathon_id", "hackathon_entry", ["hackathon_id"])
    op.create_index("ix_hackathon_entry_user_id", "hackathon_entry", ["user_id"])


def downgrade() -> None:
    raise NotImplementedError("Migrations are additive only; restore a backup instead of downgrading")
