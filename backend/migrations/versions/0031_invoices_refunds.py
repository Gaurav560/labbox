"""Tax invoices and refunds for Pro payments (owner, 9 December; app/billing.py). Additive only.

Revision ID: 0031
Revises: 0030
"""
import sqlalchemy as sa
from alembic import op

revision = "0031"
down_revision = "0030"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("payment", sa.Column("buyer_name", sa.String(), nullable=False, server_default=""))
    op.add_column("payment", sa.Column("buyer_email", sa.String(), nullable=True))
    op.add_column("payment", sa.Column("buyer_state", sa.String(), nullable=False, server_default=""))
    op.add_column("payment", sa.Column("buyer_gstin", sa.String(), nullable=True))
    op.add_column("payment", sa.Column("buyer_company", sa.String(), nullable=True))
    op.add_column("payment", sa.Column("invoice_no", sa.String(), nullable=True))
    op.add_column("payment", sa.Column("refunded_at", sa.DateTime(), nullable=True))
    op.add_column("payment", sa.Column("refund_paise", sa.Integer(), nullable=False, server_default="0"))
    op.create_index("ix_payment_invoice_no", "payment", ["invoice_no"], unique=True)


def downgrade() -> None:
    raise NotImplementedError("Migrations are additive only; restore a backup instead of downgrading")
