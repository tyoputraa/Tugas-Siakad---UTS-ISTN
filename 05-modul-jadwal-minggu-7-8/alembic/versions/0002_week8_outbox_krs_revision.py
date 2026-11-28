"""Week 8 schema: outbox_events table, notifications.delivery_status/outbox_event_id, krs_change_histories.actor.

Revision ID: 0002_week8_outbox_krs_revision
Revises: 0001_initial_schema
Create Date: 2026-11-23
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0002_week8_outbox_krs_revision"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "outbox_events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("event_type", sa.String(length=40), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="PENDING"),
        sa.Column("idempotency_key", sa.String(length=120), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key"),
    )
    op.create_index("idx_outbox_status_created", "outbox_events", ["status", "created_at"], unique=False)
    op.create_index("idx_outbox_idempotency_key", "outbox_events", ["idempotency_key"], unique=True)

    with op.batch_alter_table("krs_change_histories") as batch_op:
        batch_op.add_column(
            sa.Column("actor", sa.String(length=30), nullable=False, server_default="SYSTEM")
        )

    with op.batch_alter_table("notifications") as batch_op:
        batch_op.add_column(
            sa.Column("delivery_status", sa.String(length=30), nullable=False, server_default="SENT")
        )
        batch_op.add_column(
            sa.Column("outbox_event_id", sa.Integer(), nullable=True)
        )


def downgrade() -> None:
    with op.batch_alter_table("notifications") as batch_op:
        batch_op.drop_column("outbox_event_id")
        batch_op.drop_column("delivery_status")

    with op.batch_alter_table("krs_change_histories") as batch_op:
        batch_op.drop_column("actor")

    op.drop_index("idx_outbox_idempotency_key", table_name="outbox_events")
    op.drop_index("idx_outbox_status_created", table_name="outbox_events")
    op.drop_table("outbox_events")
