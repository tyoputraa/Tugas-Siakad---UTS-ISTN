"""Initial schema: users, students, courses, semesters, grades, grade_history, trigger & view.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-11-25 13:00:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

from app.db.database import TRIGGER_GRADE_UPDATE_SQL, VIEW_STUDENT_GRADE_HISTORY_SQL

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("username", sa.String(length=50), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("nidn", sa.String(length=30), nullable=True),
        sa.Column("email", sa.String(length=120), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False, server_default="dosen"),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
        sa.UniqueConstraint("nidn"),
        sa.UniqueConstraint("username"),
    )
    op.create_index("ix_users_username", "users", ["username"], unique=True)

    op.create_table(
        "students",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("nim", sa.String(length=25), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("program_studi", sa.String(length=100), nullable=False),
        sa.Column("angkatan", sa.Integer(), nullable=False),
        sa.Column("email", sa.String(length=120), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="Aktif"),
        sa.Column("ipk", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("total_sks", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("nim"),
    )
    op.create_index("ix_students_nim", "students", ["nim"], unique=True)

    op.create_table(
        "courses",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("code", sa.String(length=20), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("sks", sa.Integer(), nullable=False),
        sa.Column("recommended_semester", sa.Integer(), nullable=True),
        sa.Column("lecturer_name", sa.String(length=120), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("sks >= 1 AND sks <= 6", name="ck_courses_sks_range"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_index("ix_courses_code", "courses", ["code"], unique=True)

    op.create_table(
        "semesters",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("code", sa.String(length=20), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("academic_year", sa.String(length=20), nullable=False),
        sa.Column("term", sa.String(length=20), nullable=False),
        sa.Column("semester_order", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_index("ix_semesters_code", "semesters", ["code"], unique=True)

    op.create_table(
        "grades",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("course_id", sa.Integer(), nullable=False),
        sa.Column("semester_id", sa.Integer(), nullable=False),
        sa.Column("letter_grade", sa.String(length=2), nullable=False),
        sa.Column("numeric_grade", sa.Float(), nullable=False),
        sa.Column("attendance_pct", sa.Float(), nullable=False, server_default="100.0"),
        sa.Column("input_by", sa.String(length=120), nullable=False, server_default="Sistem"),
        sa.Column("last_changed_by", sa.String(length=120), nullable=True),
        sa.Column("last_change_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "letter_grade IN ('A', 'B', 'C', 'D', 'E')", name="ck_grades_letter_valid"
        ),
        sa.CheckConstraint(
            "attendance_pct >= 75.0 AND attendance_pct <= 100.0",
            name="ck_grades_attendance_min75",
        ),
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["semester_id"], ["semesters.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "student_id", "course_id", "semester_id", name="uq_grade_student_course_semester"
        ),
    )
    op.create_index("ix_grades_course_id", "grades", ["course_id"], unique=False)
    op.create_index("ix_grades_semester_id", "grades", ["semester_id"], unique=False)
    op.create_index("ix_grades_student_id", "grades", ["student_id"], unique=False)

    op.create_table(
        "grade_history",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("grade_id", sa.Integer(), nullable=False),
        sa.Column("old_value", sa.String(length=50), nullable=True),
        sa.Column("new_value", sa.String(length=50), nullable=False),
        sa.Column("changed_by", sa.String(length=120), nullable=False),
        sa.Column("changed_at", sa.DateTime(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["grade_id"], ["grades.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_grade_history_grade_id", "grade_history", ["grade_id"], unique=False)

    # Buat database trigger untuk audit trail otomatis & view riwayat per mahasiswa
    op.execute(TRIGGER_GRADE_UPDATE_SQL)
    op.execute(VIEW_STUDENT_GRADE_HISTORY_SQL)


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS v_student_grade_history;")
    op.execute("DROP TRIGGER IF EXISTS trg_grades_after_update;")
    op.drop_index("ix_grade_history_grade_id", table_name="grade_history")
    op.drop_table("grade_history")
    op.drop_index("ix_grades_student_id", table_name="grades")
    op.drop_index("ix_grades_semester_id", table_name="grades")
    op.drop_index("ix_grades_course_id", table_name="grades")
    op.drop_table("grades")
    op.drop_index("ix_semesters_code", table_name="semesters")
    op.drop_table("semesters")
    op.drop_index("ix_courses_code", table_name="courses")
    op.drop_table("courses")
    op.drop_index("ix_students_nim", table_name="students")
    op.drop_table("students")
    op.drop_index("ix_users_username", table_name="users")
    op.drop_table("users")
