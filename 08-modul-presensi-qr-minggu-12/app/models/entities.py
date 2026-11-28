"""Entitas domain ORM dengan enkapsulasi perilaku bisnis (PBO)."""
from __future__ import annotations

import enum
import math
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

DAY_NAMES_ID: dict[int, str] = {
    0: "Senin",
    1: "Selasa",
    2: "Rabu",
    3: "Kamis",
    4: "Jumat",
    5: "Sabtu",
    6: "Minggu",
}


class AttendanceStatus(str, enum.Enum):
    """Status kehadiran mahasiswa pada sesi perkuliahan."""

    HADIR = "hadir"
    TERLAMBAT = "terlambat"
    TIDAK_HADIR = "tidak_hadir"


def _ensure_utc(dt: datetime) -> datetime:
    """Menormalisasi datetime menjadi timezone-aware UTC untuk perbandingan akurat."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class Student(Base):
    """Entitas Mahasiswa."""

    __tablename__ = "students"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nim: Mapped[str] = mapped_column(String(20), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(150), unique=True, nullable=False)
    program_studi: Mapped[str] = mapped_column(String(100), nullable=False, default="Teknik Informatika")
    angkatan: Mapped[int] = mapped_column(Integer, nullable=False, default=2024)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    enrollments: Mapped[list["Enrollment"]] = relationship(
        "Enrollment", back_populates="student", cascade="all, delete-orphan"
    )
    attendances: Mapped[list["Attendance"]] = relationship(
        "Attendance", back_populates="student", cascade="all, delete-orphan"
    )

    @property
    def display_label(self) -> str:
        return f"{self.nim} - {self.name}"

    def is_enrolled_in(self, course_id: int) -> bool:
        """Memeriksa apakah mahasiswa aktif terdaftar pada mata kuliah tertentu."""
        return any(e.course_id == course_id and e.is_active for e in self.enrollments)


class Lecturer(Base):
    """Entitas Dosen pengampu mata kuliah."""

    __tablename__ = "lecturers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nidn: Mapped[str] = mapped_column(String(25), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(150), unique=True, nullable=False)
    department: Mapped[str] = mapped_column(String(100), nullable=False, default="Teknik Informatika")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    courses: Mapped[list["Course"]] = relationship("Course", back_populates="lecturer")


class Course(Base):
    """Entitas Mata Kuliah."""

    __tablename__ = "courses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    sks: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    semester: Mapped[str] = mapped_column(String(40), nullable=False, default="Ganjil 2026/2027")
    lecturer_id: Mapped[int] = mapped_column(ForeignKey("lecturers.id"), nullable=False, index=True)

    lecturer: Mapped["Lecturer"] = relationship("Lecturer", back_populates="courses")
    schedules: Mapped[list["Schedule"]] = relationship(
        "Schedule", back_populates="course", cascade="all, delete-orphan"
    )
    enrollments: Mapped[list["Enrollment"]] = relationship(
        "Enrollment", back_populates="course", cascade="all, delete-orphan"
    )

    @property
    def full_title(self) -> str:
        return f"{self.code} - {self.name}"


class Schedule(Base):
    """Entitas Jadwal Perkuliahan (kelas, hari, jam, ruangan, geofence)."""

    __tablename__ = "schedules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"), nullable=False, index=True)
    class_name: Mapped[str] = mapped_column(String(40), nullable=False, default="Kelas A")
    day_of_week: Mapped[int] = mapped_column(Integer, nullable=False, index=True)  # 0=Senin .. 6=Minggu
    start_time: Mapped[str] = mapped_column(String(5), nullable=False)  # HH:MM
    end_time: Mapped[str] = mapped_column(String(5), nullable=False)  # HH:MM
    room: Mapped[str] = mapped_column(String(80), nullable=False)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    geofence_radius_meters: Mapped[float] = mapped_column(Float, nullable=False, default=150.0)
    require_geolocation: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    course: Mapped["Course"] = relationship("Course", back_populates="schedules")
    sessions: Mapped[list["AttendanceSession"]] = relationship(
        "AttendanceSession", back_populates="schedule", cascade="all, delete-orphan"
    )
    attendances: Mapped[list["Attendance"]] = relationship(
        "Attendance", back_populates="schedule"
    )

    @property
    def day_name(self) -> str:
        return DAY_NAMES_ID.get(self.day_of_week, f"Hari-{self.day_of_week}")

    @property
    def time_range(self) -> str:
        return f"{self.start_time} - {self.end_time}"

    def is_scheduled_on(self, local_dt: datetime) -> bool:
        """Memeriksa apakah jadwal ini berlangsung pada hari dari local_dt."""
        return self.is_active and self.day_of_week == local_dt.weekday()

    def distance_to_meters(self, latitude: float, longitude: float) -> float | None:
        """Menghitung jarak Haversine (meter) antara titik lokasi mahasiswa dan ruang kuliah."""
        if self.latitude is None or self.longitude is None:
            return None
        earth_radius_m = 6_371_000.0
        lat1 = math.radians(self.latitude)
        lat2 = math.radians(latitude)
        d_lat = math.radians(latitude - self.latitude)
        d_lon = math.radians(longitude - self.longitude)
        a = (
            math.sin(d_lat / 2.0) ** 2
            + math.cos(lat1) * math.cos(lat2) * math.sin(d_lon / 2.0) ** 2
        )
        c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
        return round(earth_radius_m * c, 2)


class Enrollment(Base):
    """Entitas pendaftaran mahasiswa pada mata kuliah."""

    __tablename__ = "enrollments"
    __table_args__ = (UniqueConstraint("student_id", "course_id", name="uq_enrollment_student_course"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), nullable=False, index=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"), nullable=False, index=True)
    enrolled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    student: Mapped["Student"] = relationship("Student", back_populates="enrollments")
    course: Mapped["Course"] = relationship("Course", back_populates="enrollments")


class AttendanceSession(Base):
    """Entitas sesi presensi per pertemuan kuliah dengan token QR unik (anti-replay)."""

    __tablename__ = "attendance_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_identifier: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    schedule_id: Mapped[int] = mapped_column(ForeignKey("schedules.id"), nullable=False, index=True)
    meeting_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    session_date: Mapped[datetime] = mapped_column(Date, nullable=False, index=True)
    topic: Mapped[str] = mapped_column(String(200), nullable=False, default="Pertemuan Reguler")

    # Token unik aktif (jti) untuk pencegahan replay attack
    active_token_jti: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    active_token: Mapped[str] = mapped_column(Text, nullable=False)

    # Waktu dimulainya sesi (acuan Hadir <= 15 mnt, Terlambat 15-30 mnt)
    session_started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    # Waktu QR terakhir di-generate dan masa berlakunya (default 15 menit)
    qr_generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    qr_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    present_window_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    late_window_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    schedule: Mapped["Schedule"] = relationship("Schedule", back_populates="sessions")
    attendances: Mapped[list["Attendance"]] = relationship(
        "Attendance", back_populates="session", cascade="all, delete-orphan"
    )

    def is_qr_expired(self, now_utc: datetime) -> bool:
        """Memeriksa apakah QR Code pada sesi ini telah melewati masa berlaku."""
        return _ensure_utc(now_utc) > _ensure_utc(self.qr_expires_at)

    def elapsed_minutes_since_start(self, now_utc: datetime) -> float:
        """Menghitung selisih menit sejak sesi presensi dimulai."""
        delta = _ensure_utc(now_utc) - _ensure_utc(self.session_started_at)
        return delta.total_seconds() / 60.0

    def evaluate_attendance_status(self, now_utc: datetime) -> AttendanceStatus | None:
        """
        Menentukan status presensi berdasarkan window waktu:
        - 0 <= elapsed <= present_window_minutes (15 mnt): HADIR
        - present_window_minutes < elapsed <= late_window_minutes (30 mnt): TERLAMBAT
        - Di luar rentang tersebut: None (ditolak)
        """
        elapsed = self.elapsed_minutes_since_start(now_utc)
        if elapsed < -1.0:
            return None
        if elapsed <= float(self.present_window_minutes):
            return AttendanceStatus.HADIR
        if elapsed <= float(self.late_window_minutes):
            return AttendanceStatus.TERLAMBAT
        return None

    def matches_active_token(self, token_jti: str) -> bool:
        """Memverifikasi bahwa token jti masih merupakan token unik aktif sesi ini."""
        return self.is_active and self.active_token_jti == token_jti


class Attendance(Base):
    """Entitas catatan presensi mahasiswa pada sebuah sesi perkuliahan."""

    __tablename__ = "attendances"
    __table_args__ = (UniqueConstraint("session_id", "student_id", name="uq_attendance_session_student"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), nullable=False, index=True)
    student_nim: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    schedule_id: Mapped[int] = mapped_column(ForeignKey("schedules.id"), nullable=False, index=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("attendance_sessions.id"), nullable=False, index=True)
    session_identifier: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    scanned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default=AttendanceStatus.HADIR.value)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    distance_meters: Mapped[float | None] = mapped_column(Float, nullable=True)
    geolocation_status: Mapped[str] = mapped_column(String(30), nullable=False, default="not_provided")
    notes: Mapped[str | None] = mapped_column(String(255), nullable=True)

    student: Mapped["Student"] = relationship("Student", back_populates="attendances")
    schedule: Mapped["Schedule"] = relationship("Schedule", back_populates="attendances")
    session: Mapped["AttendanceSession"] = relationship("AttendanceSession", back_populates="attendances")


class ScanAuditLog(Base):
    """Audit trail setiap percobaan scan QR (berhasil maupun ditolak) untuk keamanan."""

    __tablename__ = "scan_audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nim: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    schedule_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    session_identifier: Mapped[str | None] = mapped_column(String(64), nullable=True)
    client_ip: Mapped[str] = mapped_column(String(64), nullable=False, default="unknown")
    outcome_status: Mapped[str] = mapped_column(String(20), nullable=False)  # hadir / terlambat / ditolak
    error_code: Mapped[str | None] = mapped_column(String(50), nullable=True)
    message: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
