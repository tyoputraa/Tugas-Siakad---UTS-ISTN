"""Model ORM SQLAlchemy untuk Modul Nilai & Transkrip Akademik."""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


def _now_local() -> datetime:
    return datetime.now().replace(microsecond=0)


class User(Base):
    """Tabel pengguna (Admin Akademik & Dosen Pengampu)."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    nidn: Mapped[Optional[str]] = mapped_column(String(30), unique=True, nullable=True)
    email: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="dosen")
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=_now_local)


class Student(Base):
    """Tabel data mahasiswa."""

    __tablename__ = "students"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nim: Mapped[str] = mapped_column(String(25), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    program_studi: Mapped[str] = mapped_column(String(100), nullable=False)
    angkatan: Mapped[int] = mapped_column(Integer, nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="Aktif")
    ipk: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    total_sks: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=_now_local)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_now_local, onupdate=_now_local
    )

    grades: Mapped[List["Grade"]] = relationship(
        "Grade", back_populates="student", cascade="all, delete-orphan"
    )


class Course(Base):
    """Tabel data mata kuliah."""

    __tablename__ = "courses"
    __table_args__ = (
        CheckConstraint("sks >= 1 AND sks <= 6", name="ck_courses_sks_range"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(20), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    sks: Mapped[int] = mapped_column(Integer, nullable=False)
    recommended_semester: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    lecturer_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=_now_local)

    grades: Mapped[List["Grade"]] = relationship("Grade", back_populates="course")


class Semester(Base):
    """Tabel periode semester akademik."""

    __tablename__ = "semesters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(20), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    academic_year: Mapped[str] = mapped_column(String(20), nullable=False)
    term: Mapped[str] = mapped_column(String(20), nullable=False)
    semester_order: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=_now_local)

    grades: Mapped[List["Grade"]] = relationship("Grade", back_populates="semester")


class Grade(Base):
    """Tabel nilai mahasiswa per mata kuliah per semester."""

    __tablename__ = "grades"
    __table_args__ = (
        UniqueConstraint(
            "student_id",
            "course_id",
            "semester_id",
            name="uq_grade_student_course_semester",
        ),
        CheckConstraint(
            "letter_grade IN ('A', 'B', 'C', 'D', 'E')",
            name="ck_grades_letter_valid",
        ),
        CheckConstraint(
            "attendance_pct >= 75.0 AND attendance_pct <= 100.0",
            name="ck_grades_attendance_min75",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("students.id", ondelete="CASCADE"), index=True, nullable=False
    )
    course_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("courses.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    semester_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("semesters.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    letter_grade: Mapped[str] = mapped_column(String(2), nullable=False)
    numeric_grade: Mapped[float] = mapped_column(Float, nullable=False)
    attendance_pct: Mapped[float] = mapped_column(Float, nullable=False, default=100.0)
    input_by: Mapped[str] = mapped_column(String(120), nullable=False, default="Sistem")
    last_changed_by: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    last_change_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=_now_local)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_now_local, onupdate=_now_local
    )

    student: Mapped["Student"] = relationship("Student", back_populates="grades")
    course: Mapped["Course"] = relationship("Course", back_populates="grades")
    semester: Mapped["Semester"] = relationship("Semester", back_populates="grades")
    history: Mapped[List["GradeHistory"]] = relationship(
        "GradeHistory", back_populates="grade", cascade="all, delete-orphan"
    )


class GradeHistory(Base):
    """Tabel audit trail perubahan nilai (diisi otomatis oleh SQLite trigger)."""

    __tablename__ = "grade_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    grade_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("grades.id", ondelete="CASCADE"), index=True, nullable=False
    )
    old_value: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    new_value: Mapped[str] = mapped_column(String(50), nullable=False)
    changed_by: Mapped[str] = mapped_column(String(120), nullable=False)
    changed_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=_now_local)
    reason: Mapped[str] = mapped_column(Text, nullable=False)

    grade: Mapped["Grade"] = relationship("Grade", back_populates="history")
