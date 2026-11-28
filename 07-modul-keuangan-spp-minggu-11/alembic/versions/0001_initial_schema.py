"""Initial payment schema for Modul Keuangan SPP

Revision ID: 0001_initial
Revises:
Create Date: 2026-11-27
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "students",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("nim", sa.String(length=32), nullable=False),
        sa.Column("nama", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=150), nullable=False),
        sa.Column("program_studi", sa.String(length=64), nullable=False),
        sa.Column("angkatan", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("nim"),
    )
    op.create_index("ix_students_nim", "students", ["nim"], unique=True)
    op.create_index("ix_students_program_studi", "students", ["program_studi"], unique=False)

    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("username", sa.String(length=64), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("student_nim", sa.String(length=32), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.ForeignKeyConstraint(["student_nim"], ["students.nim"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("username"),
    )
    op.create_index("ix_users_username", "users", ["username"], unique=True)

    op.create_table(
        "semester_configs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("due_days", sa.Integer(), nullable=False),
        sa.Column("is_current", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_index("ix_semester_configs_code", "semester_configs", ["code"], unique=True)

    op.create_table(
        "payment_method",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("code", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_index("ix_payment_method_code", "payment_method", ["code"], unique=True)

    op.create_table(
        "billing",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("invoice_number", sa.String(length=50), nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("nim", sa.String(length=32), nullable=False),
        sa.Column("semester", sa.String(length=32), nullable=False),
        sa.Column("program_studi", sa.String(length=64), nullable=False),
        sa.Column("base_amount", sa.Integer(), nullable=False),
        sa.Column("penalty_amount", sa.Integer(), nullable=False),
        sa.Column("total", sa.Integer(), nullable=False),
        sa.Column("amount_paid", sa.Integer(), nullable=False),
        sa.Column("remaining_amount", sa.Integer(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.ForeignKeyConstraint(["nim"], ["students.nim"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("invoice_number"),
        sa.UniqueConstraint("nim", "semester", name="uq_billing_nim_semester"),
    )
    op.create_index("ix_billing_invoice_number", "billing", ["invoice_number"], unique=True)
    op.create_index("ix_billing_student_id", "billing", ["student_id"], unique=False)
    op.create_index("ix_billing_nim", "billing", ["nim"], unique=False)
    op.create_index("ix_billing_semester", "billing", ["semester"], unique=False)
    op.create_index("ix_billing_program_studi", "billing", ["program_studi"], unique=False)
    op.create_index("ix_billing_due_date", "billing", ["due_date"], unique=False)
    op.create_index("ix_billing_status", "billing", ["status"], unique=False)

    op.create_table(
        "payment",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("billing_id", sa.Integer(), nullable=False),
        sa.Column("payment_method_id", sa.Integer(), nullable=True),
        sa.Column("transaction_id", sa.String(length=80), nullable=False),
        sa.Column("amount", sa.Integer(), nullable=False),
        sa.Column("payment_method", sa.String(length=100), nullable=False),
        sa.Column("payment_date", sa.DateTime(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("receipt_number", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.ForeignKeyConstraint(["billing_id"], ["billing.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["payment_method_id"], ["payment_method.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("receipt_number"),
        sa.UniqueConstraint("transaction_id"),
    )
    op.create_index("ix_payment_billing_id", "payment", ["billing_id"], unique=False)
    op.create_index("ix_payment_transaction_id", "payment", ["transaction_id"], unique=True)
    op.create_index("ix_payment_payment_date", "payment", ["payment_date"], unique=False)
    op.create_index("ix_payment_status", "payment", ["status"], unique=False)

    op.create_table(
        "reminder_log",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("billing_id", sa.Integer(), nullable=False),
        sa.Column("nim", sa.String(length=32), nullable=False),
        sa.Column("reminder_type", sa.String(length=40), nullable=False),
        sa.Column("channel", sa.String(length=40), nullable=False),
        sa.Column("recipient_email", sa.String(length=150), nullable=False),
        sa.Column("subject", sa.String(length=200), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("sent_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["billing_id"], ["billing.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("billing_id", "reminder_type", name="uq_reminder_billing_type"),
    )
    op.create_index("ix_reminder_log_billing_id", "reminder_log", ["billing_id"], unique=False)
    op.create_index("ix_reminder_log_nim", "reminder_log", ["nim"], unique=False)
    op.create_index("ix_reminder_log_reminder_type", "reminder_log", ["reminder_type"], unique=False)

    op.create_table(
        "receipt_log",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("payment_id", sa.Integer(), nullable=False),
        sa.Column("receipt_number", sa.String(length=64), nullable=False),
        sa.Column("recipient_email", sa.String(length=150), nullable=False),
        sa.Column("subject", sa.String(length=200), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("delivery_channel", sa.String(length=40), nullable=False),
        sa.Column("delivery_status", sa.String(length=40), nullable=False),
        sa.Column("sent_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["payment_id"], ["payment.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("payment_id"),
        sa.UniqueConstraint("receipt_number"),
    )
    op.create_index("ix_receipt_log_receipt_number", "receipt_log", ["receipt_number"], unique=True)

    op.create_table(
        "webhook_log",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("transaction_id", sa.String(length=80), nullable=False),
        sa.Column("billing_id", sa.Integer(), nullable=True),
        sa.Column("payload_json", sa.Text(), nullable=False),
        sa.Column("signature_valid", sa.Boolean(), nullable=False),
        sa.Column("http_status", sa.Integer(), nullable=False),
        sa.Column("result_status", sa.String(length=40), nullable=False),
        sa.Column("response_message", sa.Text(), nullable=False),
        sa.Column("received_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_webhook_log_transaction_id", "webhook_log", ["transaction_id"], unique=False)

    op.create_table(
        "system_settings",
        sa.Column("key", sa.String(length=80), nullable=False),
        sa.Column("value", sa.String(length=255), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.PrimaryKeyConstraint("key"),
    )

    op.create_table(
        "krs_submissions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("nim", sa.String(length=32), nullable=False),
        sa.Column("semester", sa.String(length=32), nullable=False),
        sa.Column("courses_json", sa.Text(), nullable=False),
        sa.Column("total_sks", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("submitted_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_krs_submissions_student_id", "krs_submissions", ["student_id"], unique=False)
    op.create_index("ix_krs_submissions_nim", "krs_submissions", ["nim"], unique=False)


def downgrade() -> None:
    op.drop_table("krs_submissions")
    op.drop_table("system_settings")
    op.drop_table("webhook_log")
    op.drop_table("receipt_log")
    op.drop_table("reminder_log")
    op.drop_table("payment")
    op.drop_table("billing")
    op.drop_table("payment_method")
    op.drop_table("semester_configs")
    op.drop_table("users")
    op.drop_table("students")
