"""add shipments

Revision ID: 3b1c2d9d61a2
Revises: 9f3c2a1b6d01
Create Date: 2026-01-01

"""

from alembic import op
import sqlalchemy as sa


revision = "3b1c2d9d61a2"
down_revision = "9f3c2a1b6d01"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "shipments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("order_id", sa.Integer(), nullable=True),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("tracking_no", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("last_event_at", sa.DateTime(), nullable=True),
        sa.Column("last_event_raw", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"]),
        sa.UniqueConstraint("provider", "tracking_no", name="uq_shipment_provider_tracking"),
    )
    op.create_index("ix_shipments_order_id", "shipments", ["order_id"])
    op.create_index("ix_shipments_provider", "shipments", ["provider"])
    op.create_index("ix_shipments_tracking_no", "shipments", ["tracking_no"])
    op.create_index("ix_shipments_status", "shipments", ["status"])
    op.create_index("ix_shipments_created_at", "shipments", ["created_at"])
    op.create_index("ix_shipments_updated_at", "shipments", ["updated_at"])


def downgrade():
    op.drop_index("ix_shipments_updated_at", table_name="shipments")
    op.drop_index("ix_shipments_created_at", table_name="shipments")
    op.drop_index("ix_shipments_status", table_name="shipments")
    op.drop_index("ix_shipments_tracking_no", table_name="shipments")
    op.drop_index("ix_shipments_provider", table_name="shipments")
    op.drop_index("ix_shipments_order_id", table_name="shipments")
    op.drop_table("shipments")

