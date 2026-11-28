"""Initial schema for Academic Scheduling System (rooms, lecturers, classes, students, schedules, krs_details, krs_change_histories, notifications, ai_logs).

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-11-23
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "rooms",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("code", sa.String(length=30), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("building", sa.String(length=80), nullable=False, server_default="Gedung A"),
        sa.Column("capacity", sa.Integer(), nullable=False),
        sa.Column("room_type", sa.String(length=50), nullable=False, server_default="Teori"),
        sa.Column("facilities", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("capacity > 0", name="ck_rooms_capacity_positive"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_index("idx_rooms_code", "rooms", ["code"], unique=False)

    op.create_table(
        "lecturers",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("nidn", sa.String(length=30), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=150), nullable=False),
        sa.Column("phone", sa.String(length=30), nullable=True),
        sa.Column(
            "department",
            sa.String(length=100),
            nullable=False,
            server_default="Teknik Informatika",
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("nidn"),
        sa.UniqueConstraint("email"),
    )
    op.create_index("idx_lecturers_nidn", "lecturers", ["nidn"], unique=False)

    op.create_table(
        "classes",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("code", sa.String(length=30), nullable=False),
        sa.Column("course_code", sa.String(length=30), nullable=False),
        sa.Column("course_name", sa.String(length=150), nullable=False),
        sa.Column("class_name", sa.String(length=30), nullable=False, server_default="A"),
        sa.Column("sks", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("semester", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("enrolled_students", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("lecturer_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("enrolled_students >= 0", name="ck_classes_enrolled_nonneg"),
        sa.CheckConstraint("sks > 0", name="ck_classes_sks_positive"),
        sa.ForeignKeyConstraint(["lecturer_id"], ["lecturers.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_index("idx_classes_code", "classes", ["code"], unique=False)

    op.create_table(
        "students",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("nim", sa.String(length=30), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=150), nullable=False),
        sa.Column("phone", sa.String(length=30), nullable=True),
        sa.Column(
            "major",
            sa.String(length=100),
            nullable=False,
            server_default="Teknik Informatika",
        ),
        sa.Column("semester", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("nim"),
        sa.UniqueConstraint("email"),
    )
    op.create_index("idx_students_nim", "students", ["nim"], unique=False)

    op.create_table(
        "schedules",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("day", sa.String(length=20), nullable=False),
        sa.Column("start_time", sa.String(length=5), nullable=False),
        sa.Column("end_time", sa.String(length=5), nullable=False),
        sa.Column("room_id", sa.Integer(), nullable=False),
        sa.Column("lecturer_id", sa.Integer(), nullable=False),
        sa.Column("class_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="ACTIVE"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("start_time < end_time", name="ck_schedules_time_order"),
        sa.ForeignKeyConstraint(["room_id"], ["rooms.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["lecturer_id"], ["lecturers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["class_id"], ["classes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_schedules_day_room", "schedules", ["day", "room_id"], unique=False)
    op.create_index("idx_schedules_day_lecturer", "schedules", ["day", "lecturer_id"], unique=False)
    op.create_index("idx_schedules_class_id", "schedules", ["class_id"], unique=False)

    op.create_table(
        "krs_details",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("kelas_id", sa.Integer(), nullable=False),
        sa.Column(
            "academic_year",
            sa.String(length=20),
            nullable=False,
            server_default="2026/2027-Ganjil",
        ),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="ACTIVE"),
        sa.Column("invalidated_reason", sa.Text(), nullable=True),
        sa.Column("invalidated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["kelas_id"], ["classes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "student_id", "kelas_id", "academic_year", name="uq_krs_student_kelas_year"
        ),
    )
    op.create_index("idx_krs_details_kelas_id", "krs_details", ["kelas_id"], unique=False)
    op.create_index("idx_krs_details_student_id", "krs_details", ["student_id"], unique=False)
    op.create_index("idx_krs_details_status", "krs_details", ["status"], unique=False)

    op.create_table(
        "krs_change_histories",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("krs_detail_id", sa.Integer(), nullable=False),
        sa.Column("schedule_id", sa.Integer(), nullable=True),
        sa.Column("event_type", sa.String(length=40), nullable=False),
        sa.Column("previous_status", sa.String(length=30), nullable=False),
        sa.Column("new_status", sa.String(length=30), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("old_schedule_snapshot", sa.Text(), nullable=True),
        sa.Column("new_schedule_snapshot", sa.Text(), nullable=True),
        sa.Column("changed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["krs_detail_id"], ["krs_details.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_krs_history_krs_id", "krs_change_histories", ["krs_detail_id"], unique=False)

    op.create_table(
        "notifications",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("event_type", sa.String(length=40), nullable=False),
        sa.Column("recipient_role", sa.String(length=20), nullable=False),
        sa.Column("recipient_id", sa.Integer(), nullable=True),
        sa.Column("recipient_name", sa.String(length=120), nullable=False),
        sa.Column("recipient_contact", sa.String(length=150), nullable=True),
        sa.Column("channel", sa.String(length=20), nullable=False, server_default="EMAIL"),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("schedule_id", sa.Integer(), nullable=True),
        sa.Column("old_schedule_json", sa.Text(), nullable=True),
        sa.Column("new_schedule_json", sa.Text(), nullable=True),
        sa.Column("affected_parties_json", sa.Text(), nullable=True),
        sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "idx_notifications_role_created", "notifications", ["recipient_role", "created_at"], unique=False
    )
    op.create_index("idx_notifications_event_type", "notifications", ["event_type"], unique=False)

    op.create_table(
        "ai_logs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("schedule_id", sa.Integer(), nullable=True),
        sa.Column("provider", sa.String(length=50), nullable=False),
        sa.Column("prompt_summary", sa.Text(), nullable=False),
        sa.Column("raw_candidates_json", sa.Text(), nullable=False),
        sa.Column("validated_alternatives_json", sa.Text(), nullable=False),
        sa.Column("rejected_candidates_json", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="SUCCESS"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_ai_logs_schedule_created", "ai_logs", ["schedule_id", "created_at"], unique=False)


def downgrade() -> None:
    op.drop_table("ai_logs")
    op.drop_table("notifications")
    op.drop_table("krs_change_histories")
    op.drop_table("krs_details")
    op.drop_table("schedules")
    op.drop_table("students")
    op.drop_table("classes")
    op.drop_table("lecturers")
    op.drop_table("rooms")
