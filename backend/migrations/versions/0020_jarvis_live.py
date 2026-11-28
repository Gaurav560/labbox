"""Jarvis live (owner's specification, specs/jarvis.md, 28 November): learner preferences, remembered facts, one row
per proactive greeting (unique per login), and one row per conversation turn. Additive only; no audio is stored.

Revision ID: 0020
Revises: 0019
"""
import sqlalchemy as sa
from alembic import op

revision = "0020"
down_revision = "0019"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "jarvis_preference",
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("user.id"), primary_key=True),
        sa.Column("address", sa.String(), nullable=True),
        sa.Column("timezone", sa.String(), nullable=True),
        sa.Column("proactive", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("memory", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "jarvis_memory",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("user.id"), nullable=False),
        sa.Column("kind", sa.String(), nullable=False, server_default="note"),
        sa.Column("text", sa.String(), nullable=False),
        sa.Column("session_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "jarvis_initiation",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("user.id"), nullable=False),
        sa.Column("login_key", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("user_id", "login_key", name="uq_jarvis_initiation_login"),
    )
    op.create_table(
        "jarvis_turn",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("session_id", sa.Integer(), sa.ForeignKey("jarvis_session.id"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("user.id"), nullable=False),
        sa.Column("turn_id", sa.String(), nullable=False),
        sa.Column("role", sa.String(), nullable=False),
        sa.Column("text", sa.String(), nullable=False, server_default=""),
        sa.Column("audio_seconds", sa.Float(), nullable=False, server_default="0"),
        sa.Column("llm_in_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("llm_cached_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("llm_out_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("tts_bytes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("stt_seconds", sa.Float(), nullable=False, server_default="0"),
        sa.Column("cost_usd", sa.Float(), nullable=False, server_default="0"),
        sa.Column("interrupted", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    # The same index names SQLModel gives index=True fields, so the schema matches the models.
    op.create_index("ix_jarvis_memory_user_id", "jarvis_memory", ["user_id"])
    op.create_index("ix_jarvis_initiation_user_id", "jarvis_initiation", ["user_id"])
    op.create_index("ix_jarvis_initiation_created_at", "jarvis_initiation", ["created_at"])
    op.create_index("ix_jarvis_turn_session_id", "jarvis_turn", ["session_id"])
    op.create_index("ix_jarvis_turn_user_id", "jarvis_turn", ["user_id"])
    op.create_index("ix_jarvis_turn_created_at", "jarvis_turn", ["created_at"])


def downgrade() -> None:
    raise NotImplementedError("Migrations are additive only; restore a backup instead of downgrading")
