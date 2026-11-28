"""Initial schema for QR attendance system.

Revision ID: 20261127_0001
Revises:
Create Date: 2026-11-27 18:50:00
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "20261127_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "students",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("nim", sa.String(length=20), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=150), nullable=False),
        sa.Column("program_studi", sa.String(length=100), nullable=False),
        sa.Column("angkatan", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("nim"),
        sa.UniqueConstraint("email"),
    )
    op.create_index("ix_students_nim", "students", ["nim"], unique=True)

    op.create_table(
        "lecturers",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("nidn", sa.String(length=25), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=150), nullable=False),
        sa.Column("department", sa.String(length=100), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("nidn"),
        sa.UniqueConstraint("email"),
    )
    op.create_index("ix_lecturers_nidn", "lecturers", ["nidn"], unique=True)

    op.create_table(
        "courses",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("code", sa.String(length=20), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("sks", sa.Integer(), nullable=False),
        sa.Column("semester", sa.String(length=40), nullable=False),
        sa.Column("lecturer_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["lecturer_id"], ["lecturers.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_index("ix_courses_code", "courses", ["code"], unique=True)
    op.create_index("ix_courses_lecturer_id", "courses", ["lecturer_id"], unique=False)

    op.create_table(
        "schedules",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("course_id", sa.Integer(), nullable=False),
        sa.Column("class_name", sa.String(length=40), nullable=False),
        sa.Column("day_of_week", sa.Integer(), nullable=False),
        sa.Column("start_time", sa.String(length=5), nullable=False),
        sa.Column("end_time", sa.String(length=5), nullable=False),
        sa.Column("room", sa.String(length=80), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("geofence_radius_meters", sa.Float(), nullable=False, server_default=sa.text("150.0")),
        sa.Column("require_geolocation", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_schedules_course_id", "schedules", ["course_id"], unique=False)
    op.create_index("ix_schedules_day_of_week", "schedules", ["day_of_week"], unique=False)

    op.create_table(
        "enrollments",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("course_id", sa.Integer(), nullable=False),
        sa.Column("enrolled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"]),
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("student_id", "course_id", name="uq_enrollment_student_course"),
    )
    op.create_index("ix_enrollments_student_id", "enrollments", ["student_id"], unique=False)
    op.create_index("ix_enrollments_course_id", "enrollments", ["course_id"], unique=False)

    op.create_table(
        "attendance_sessions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("session_identifier", sa.String(length=64), nullable=False),
        sa.Column("schedule_id", sa.Integer(), nullable=False),
        sa.Column("meeting_number", sa.Integer(), nullable=False),
        sa.Column("session_date", sa.Date(), nullable=False),
        sa.Column("topic", sa.String(length=200), nullable=False),
        sa.Column("active_token_jti", sa.String(length=64), nullable=False),
        sa.Column("active_token", sa.Text(), nullable=False),
        sa.Column("session_started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("qr_generated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("qr_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("present_window_minutes", sa.Integer(), nullable=False, server_default=sa.text("15")),
        sa.Column("late_window_minutes", sa.Integer(), nullable=False, server_default=sa.text("30")),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.ForeignKeyConstraint(["schedule_id"], ["schedules.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("session_identifier"),
        sa.UniqueConstraint("active_token_jti"),
    )
    op.create_index("ix_attendance_sessions_identifier", "attendance_sessions", ["session_identifier"], unique=True)
    op.create_index("ix_attendance_sessions_schedule_id", "attendance_sessions", ["schedule_id"], unique=False)
    op.create_index("ix_attendance_sessions_date", "attendance_sessions", ["session_date"], unique=False)
    op.create_index("ix_attendance_sessions_jti", "attendance_sessions", ["active_token_jti"], unique=True)

    op.create_table(
        "attendances",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("student_nim", sa.String(length=20), nullable=False),
        sa.Column("schedule_id", sa.Integer(), nullable=False),
        sa.Column("session_id", sa.Integer(), nullable=False),
        sa.Column("session_identifier", sa.String(length=64), nullable=False),
        sa.Column("scanned_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("distance_meters", sa.Float(), nullable=True),
        sa.Column("geolocation_status", sa.String(length=30), nullable=False),
        sa.Column("notes", sa.String(length=255), nullable=True),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"]),
        sa.ForeignKeyConstraint(["schedule_id"], ["schedules.id"]),
        sa.ForeignKeyConstraint(["session_id"], ["attendance_sessions.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("session_id", "student_id", name="uq_attendance_session_student"),
    )
    op.create_index("ix_attendances_student_id", "attendances", ["student_id"], unique=False)
    op.create_index("ix_attendances_student_nim", "attendances", ["student_nim"], unique=False)
    op.create_index("ix_attendances_schedule_id", "attendances", ["schedule_id"], unique=False)
    op.create_index("ix_attendances_session_id", "attendances", ["session_id"], unique=False)
    op.create_index("ix_attendances_session_identifier", "attendances", ["session_identifier"], unique=False)

    op.create_table(
        "scan_audit_logs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("nim", sa.String(length=30), nullable=False),
        sa.Column("schedule_id", sa.Integer(), nullable=True),
        sa.Column("session_identifier", sa.String(length=64), nullable=True),
        sa.Column("client_ip", sa.String(length=64), nullable=False),
        sa.Column("outcome_status", sa.String(length=20), nullable=False),
        sa.Column("error_code", sa.String(length=50), nullable=True),
        sa.Column("message", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_scan_audit_logs_nim", "scan_audit_logs", ["nim"], unique=False)


def downgrade() -> None:
    op.drop_table("scan_audit_logs")
    op.drop_table("attendances")
    op.drop_table("attendance_sessions")
    op.drop_table("enrollments")
    op.drop_table("schedules")
    op.drop_table("courses")
    op.drop_table("lecturers")
    op.drop_table("students")
