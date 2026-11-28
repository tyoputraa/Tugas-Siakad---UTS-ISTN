"""Relational database entities with foreign keys, constraints, and indexes."""

from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Room(Base):
    """Ruangan kuliah beserta kapasitas maksimum mahasiswa."""

    __tablename__ = "rooms"
    __table_args__ = (
        CheckConstraint("capacity > 0", name="ck_rooms_capacity_positive"),
        Index("idx_rooms_code", "code"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    building: Mapped[str] = mapped_column(String(80), nullable=False, default="Gedung A")
    capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    room_type: Mapped[str] = mapped_column(String(50), nullable=False, default="Teori")
    facilities: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    schedules: Mapped[list[Schedule]] = relationship(
        "Schedule", back_populates="room", cascade="all, delete-orphan"
    )


class Lecturer(Base):
    """Data dosen pengampu mata kuliah."""

    __tablename__ = "lecturers"
    __table_args__ = (Index("idx_lecturers_nidn", "nidn"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nidn: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(150), unique=True, nullable=False)
    phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    department: Mapped[str] = mapped_column(
        String(100), nullable=False, default="Teknik Informatika"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    classes: Mapped[list[CourseClass]] = relationship(
        "CourseClass", back_populates="default_lecturer"
    )
    schedules: Mapped[list[Schedule]] = relationship(
        "Schedule", back_populates="lecturer", cascade="all, delete-orphan"
    )


class CourseClass(Base):
    """Data kelas perkuliahan (tabel `classes`) beserta mata kuliah & jumlah mahasiswa."""

    __tablename__ = "classes"
    __table_args__ = (
        CheckConstraint("enrolled_students >= 0", name="ck_classes_enrolled_nonneg"),
        CheckConstraint("sks > 0", name="ck_classes_sks_positive"),
        Index("idx_classes_code", "code"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    course_code: Mapped[str] = mapped_column(String(30), nullable=False)
    course_name: Mapped[str] = mapped_column(String(150), nullable=False)
    class_name: Mapped[str] = mapped_column(String(30), nullable=False, default="A")
    sks: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    semester: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    enrolled_students: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    lecturer_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("lecturers.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    default_lecturer: Mapped[Lecturer | None] = relationship(
        "Lecturer", back_populates="classes"
    )
    schedules: Mapped[list[Schedule]] = relationship(
        "Schedule", back_populates="course_class", cascade="all, delete-orphan"
    )
    krs_details: Mapped[list[KrsDetail]] = relationship(
        "KrsDetail", back_populates="course_class", cascade="all, delete-orphan"
    )


class Student(Base):
    """Data mahasiswa yang mengambil kelas melalui KRS."""

    __tablename__ = "students"
    __table_args__ = (Index("idx_students_nim", "nim"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nim: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(150), unique=True, nullable=False)
    phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    major: Mapped[str] = mapped_column(
        String(100), nullable=False, default="Teknik Informatika"
    )
    semester: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    krs_details: Mapped[list[KrsDetail]] = relationship(
        "KrsDetail", back_populates="student", cascade="all, delete-orphan"
    )


class Schedule(Base):
    """Jadwal perkuliahan: hari, jam mulai, jam selesai, ruangan, dosen, dan kelas."""

    __tablename__ = "schedules"
    __table_args__ = (
        CheckConstraint("start_time < end_time", name="ck_schedules_time_order"),
        Index("idx_schedules_day_room", "day", "room_id"),
        Index("idx_schedules_day_lecturer", "day", "lecturer_id"),
        Index("idx_schedules_class_id", "class_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    day: Mapped[str] = mapped_column(String(20), nullable=False)
    start_time: Mapped[str] = mapped_column(String(5), nullable=False)  # HH:MM
    end_time: Mapped[str] = mapped_column(String(5), nullable=False)  # HH:MM
    room_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("rooms.id", ondelete="CASCADE"), nullable=False
    )
    lecturer_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("lecturers.id", ondelete="CASCADE"), nullable=False
    )
    class_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("classes.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="ACTIVE")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    room: Mapped[Room] = relationship("Room", back_populates="schedules")
    lecturer: Mapped[Lecturer] = relationship("Lecturer", back_populates="schedules")
    course_class: Mapped[CourseClass] = relationship(
        "CourseClass", back_populates="schedules"
    )


class KrsDetail(Base):
    """Detail KRS mahasiswa dengan kolom relasi `kelas_id` -> `classes.id`."""

    __tablename__ = "krs_details"
    __table_args__ = (
        UniqueConstraint("student_id", "kelas_id", "academic_year", name="uq_krs_student_kelas_year"),
        Index("idx_krs_details_kelas_id", "kelas_id"),
        Index("idx_krs_details_student_id", "student_id"),
        Index("idx_krs_details_status", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False
    )
    kelas_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("classes.id", ondelete="CASCADE"), nullable=False
    )
    academic_year: Mapped[str] = mapped_column(
        String(20), nullable=False, default="2026/2027-Ganjil"
    )
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="ACTIVE"
    )  # DRAFT, SUBMITTED, APPROVED, ACTIVE, REVISION, REJECTED, DROPPED
    invalidated_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    invalidated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    student: Mapped[Student] = relationship("Student", back_populates="krs_details")
    course_class: Mapped[CourseClass] = relationship(
        "CourseClass", back_populates="krs_details"
    )
    histories: Mapped[list[KrsChangeHistory]] = relationship(
        "KrsChangeHistory", back_populates="krs_detail", cascade="all, delete-orphan"
    )


class KrsChangeHistory(Base):
    """Riwayat perubahan status KRS akibat perubahan/penghapusan jadwal kelas."""

    __tablename__ = "krs_change_histories"
    __table_args__ = (Index("idx_krs_history_krs_id", "krs_detail_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    krs_detail_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("krs_details.id", ondelete="CASCADE"), nullable=False
    )
    schedule_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    event_type: Mapped[str] = mapped_column(String(40), nullable=False)
    previous_status: Mapped[str] = mapped_column(String(30), nullable=False)
    new_status: Mapped[str] = mapped_column(String(30), nullable=False)
    actor: Mapped[str] = mapped_column(String(30), nullable=False, default="SYSTEM")
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    old_schedule_snapshot: Mapped[str | None] = mapped_column(Text, nullable=True)
    new_schedule_snapshot: Mapped[str | None] = mapped_column(Text, nullable=True)
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    krs_detail: Mapped[KrsDetail] = relationship(
        "KrsDetail", back_populates="histories"
    )


class Notification(Base):
    """Log notifikasi persisten hasil Observer Pattern (Mahasiswa, Dosen, Admin)."""

    __tablename__ = "notifications"
    __table_args__ = (
        Index("idx_notifications_role_created", "recipient_role", "created_at"),
        Index("idx_notifications_event_type", "event_type"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_type: Mapped[str] = mapped_column(String(40), nullable=False)
    recipient_role: Mapped[str] = mapped_column(
        String(20), nullable=False
    )  # STUDENT, LECTURER, ADMIN
    recipient_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    recipient_name: Mapped[str] = mapped_column(String(120), nullable=False)
    recipient_contact: Mapped[str | None] = mapped_column(String(150), nullable=True)
    channel: Mapped[str] = mapped_column(
        String(20), nullable=False, default="EMAIL"
    )  # EMAIL, SMS, PUSH
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    schedule_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    old_schedule_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    new_schedule_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    affected_parties_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    delivery_status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="SENT"
    )  # PENDING, SENT, FAILED
    outbox_event_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class OutboxEvent(Base):
    """Transactional Outbox table ensuring reliable, idempotent post-commit event dispatch."""

    __tablename__ = "outbox_events"
    __table_args__ = (
        Index("idx_outbox_status_created", "status", "created_at"),
        Index("idx_outbox_idempotency_key", "idempotency_key", unique=True),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_type: Mapped[str] = mapped_column(String(40), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="PENDING"
    )  # PENDING, PROCESSING, PROCESSED, FAILED
    idempotency_key: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    processed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class AiLog(Base):
    """Log permintaan dan hasil rekomendasi AI Rescheduling beserta status validasi."""

    __tablename__ = "ai_logs"
    __table_args__ = (Index("idx_ai_logs_schedule_created", "schedule_id", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    schedule_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    prompt_summary: Mapped[str] = mapped_column(Text, nullable=False)
    raw_candidates_json: Mapped[str] = mapped_column(Text, nullable=False)
    validated_alternatives_json: Mapped[str] = mapped_column(Text, nullable=False)
    rejected_candidates_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="SUCCESS")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
