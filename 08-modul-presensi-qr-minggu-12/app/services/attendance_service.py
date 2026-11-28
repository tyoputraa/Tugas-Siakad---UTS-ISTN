"""Attendance Recording & Validation Service (PBO)."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.config import Settings, get_settings
from app.exceptions import (
    AttendanceAppError,
    DuplicateAttendanceError,
    ExpiredTokenError,
    NotEnrolledError,
    OutsideTimeWindowError,
    ReplayAttackError,
    ScheduleNotFoundError,
    ScheduleNotTodayError,
    SessionMismatchError,
    StudentNotFoundError,
)
from app.models.entities import (
    Attendance,
    AttendanceSession,
    AttendanceStatus,
    Course,
    DAY_NAMES_ID,
    Enrollment,
    ScanAuditLog,
    Schedule,
    Student,
)
from app.security import GeolocationService, InputValidator
from app.services.qr_code_service import QRCodeService


class AttendanceService:
    """
    Service PBO untuk pencatatan presensi mahasiswa melalui QR Code:
    - Validasi input NIM & token
    - Verifikasi JWT (signature, payload, expiration)
    - Validasi token unik & anti-replay terhadap sesi aktif di database
    - Validasi jadwal kuliah berlangsung hari ini
    - Validasi enrollment mahasiswa pada mata kuliah
    - Pencegahan presensi ganda
    - Penentuan status Hadir (<=15 mnt), Terlambat (15-30 mnt), Ditolak (>30 mnt)
    - Validasi geolokasi opsional (Haversine)
    - Pencatatan audit log untuk setiap percobaan scan
    """

    def __init__(
        self,
        qr_service: QRCodeService | None = None,
        settings: Settings | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._qr_service = qr_service or QRCodeService(self._settings)

    def _log_audit(
        self,
        db: Session,
        *,
        nim: str,
        schedule_id: int | None,
        session_identifier: str | None,
        client_ip: str,
        outcome_status: str,
        error_code: str | None,
        message: str,
    ) -> None:
        log = ScanAuditLog(
            nim=(nim or "-")[:30],
            schedule_id=schedule_id,
            session_identifier=session_identifier[:64] if session_identifier else None,
            client_ip=(client_ip or "unknown")[:64],
            outcome_status=outcome_status,
            error_code=error_code,
            message=message[:255],
        )
        db.add(log)
        db.commit()

    def record_scan(
        self,
        db: Session,
        *,
        token: str,
        nim: str,
        client_ip: str = "unknown",
        expected_schedule_id: int | None = None,
        expected_session_identifier: str | None = None,
        latitude: float | None = None,
        longitude: float | None = None,
        now_utc: datetime | None = None,
    ) -> dict[str, Any]:
        """Menjalankan seluruh pipeline validasi presensi QR Code dan menyimpan hasil ke DB."""
        current_utc = (now_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
        current_local = current_utc.astimezone(self._settings.timezone)

        resolved_schedule_id: int | None = expected_schedule_id
        resolved_session_id: str | None = expected_session_identifier
        cleaned_nim = (nim or "").strip()

        try:
            # 1. Validasi format input NIM & token
            cleaned_nim = InputValidator.sanitize_and_validate_nim(nim)
            cleaned_token = InputValidator.validate_token_string(token)

            # 2 & 3. Decode JWT, cek tanda tangan HS256 & cek masa berlaku (exp)
            payload = self._qr_service.decode_and_verify_token(cleaned_token, now_utc=current_utc)

            # 4. Extract schedule_id, session_id, jti dari token
            schedule_id = int(payload["schedule_id"])
            token_session_id = str(payload["session_id"])
            token_jti = str(payload["jti"])
            resolved_schedule_id = schedule_id
            resolved_session_id = token_session_id

            # 4b. Pastikan token tidak digunakan untuk kelas/sesi lain jika konteks kelas dikirim
            if expected_schedule_id is not None and int(expected_schedule_id) != schedule_id:
                raise SessionMismatchError(
                    "Token QR tidak cocok dengan jadwal kuliah yang dipilih."
                )
            if (
                expected_session_identifier is not None
                and expected_session_identifier.strip()
                and expected_session_identifier.strip() != token_session_id
            ):
                raise SessionMismatchError(
                    "Token QR tidak sesuai dengan sesi presensi yang dituju."
                )

            # Query jadwal kuliah
            schedule = db.scalar(
                select(Schedule)
                .options(joinedload(Schedule.course).joinedload(Course.lecturer))
                .where(Schedule.id == schedule_id)
            )
            if schedule is None or not schedule.is_active:
                raise ScheduleNotFoundError(
                    f"Jadwal kuliah (ID {schedule_id}) tidak ditemukan atau sudah tidak aktif."
                )

            # Query sesi presensi & verifikasi anti-replay (token unik per sesi)
            session_obj = db.scalar(
                select(AttendanceSession).where(
                    AttendanceSession.session_identifier == token_session_id
                )
            )
            if session_obj is None:
                raise SessionMismatchError(
                    "Sesi presensi untuk QR Code ini tidak terdaftar di sistem."
                )
            if session_obj.schedule_id != schedule.id:
                raise SessionMismatchError(
                    "Token QR tidak sesuai dengan jadwal kuliah sesi presensi tersebut."
                )
            if not session_obj.matches_active_token(token_jti):
                raise ReplayAttackError(
                    "Token QR sudah tidak aktif atau telah digantikan oleh token baru (anti-replay)."
                )
            if session_obj.is_qr_expired(current_utc):
                raise ExpiredTokenError(
                    "QR Code sudah kedaluwarsa (melebihi batas waktu berlaku QR)."
                )

            # 5. Periksa apakah jadwal kuliah berlangsung pada hari ini
            if not schedule.is_scheduled_on(current_local):
                today_name = DAY_NAMES_ID.get(current_local.weekday(), str(current_local.weekday()))
                raise ScheduleNotTodayError(
                    message=(
                        f"Jadwal kuliah {schedule.course.code} ({schedule.course.name}) berlangsung "
                        f"pada hari {schedule.day_name}, bukan hari ini ({today_name})."
                    ),
                    details={
                        "schedule_day": schedule.day_name,
                        "today_day": today_name,
                    },
                )

            # 6. Periksa apakah mahasiswa terdaftar di sistem & pada mata kuliah ini
            student = db.scalar(select(Student).where(Student.nim == cleaned_nim))
            if student is None or not student.is_active:
                raise StudentNotFoundError(
                    f"Mahasiswa dengan NIM '{cleaned_nim}' tidak ditemukan atau tidak aktif."
                )

            enrollment = db.scalar(
                select(Enrollment).where(
                    Enrollment.student_id == student.id,
                    Enrollment.course_id == schedule.course_id,
                    Enrollment.is_active.is_(True),
                )
            )
            if enrollment is None:
                raise NotEnrolledError(
                    f"Mahasiswa {student.name} ({student.nim}) tidak terdaftar pada mata kuliah "
                    f"{schedule.course.code} - {schedule.course.name}."
                )

            # 7. Periksa presensi ganda (duplicate check) pada sesi ini
            existing_attendance = db.scalar(
                select(Attendance).where(
                    Attendance.session_id == session_obj.id,
                    Attendance.student_id == student.id,
                )
            )
            if existing_attendance is not None:
                raise DuplicateAttendanceError(
                    message=(
                        f"Mahasiswa {student.name} ({student.nim}) sudah melakukan presensi "
                        f"pada sesi ini dengan status '{existing_attendance.status}'."
                    ),
                    details={
                        "existing_status": existing_attendance.status,
                        "scanned_at": existing_attendance.scanned_at.isoformat(),
                    },
                )

            # 8. Evaluasi window waktu presensi (Hadir <= 15 mnt, Terlambat 15-30 mnt, >30 mnt ditolak)
            computed_status = session_obj.evaluate_attendance_status(current_utc)
            elapsed_min = round(session_obj.elapsed_minutes_since_start(current_utc), 2)
            if computed_status is None:
                raise OutsideTimeWindowError(
                    message=(
                        f"Presensi ditolak: waktu scan ({elapsed_min:.1f} menit sejak sesi dimulai) "
                        f"berada di luar window yang diizinkan (maksimal {session_obj.late_window_minutes} menit)."
                    ),
                    details={
                        "elapsed_minutes": elapsed_min,
                        "max_allowed_minutes": session_obj.late_window_minutes,
                    },
                )

            # 9. Validasi geolokasi opsional (hanya menolak jika lokasi dikirim & di luar radius,
            #    atau jika ruangan memang mewajibkan geolokasi)
            geo_result = GeolocationService.validate_location(
                room_lat=schedule.latitude,
                room_lng=schedule.longitude,
                radius_meters=schedule.geofence_radius_meters,
                require_geolocation=schedule.require_geolocation,
                student_lat=latitude,
                student_lng=longitude,
            )

            # 10. Simpan presensi ke database
            status_value = computed_status.value
            status_label = "Tepat Waktu" if computed_status == AttendanceStatus.HADIR else "Terlambat"
            note_text = f"Scan QR berhasil ({status_label}, +{elapsed_min:.1f} menit)"

            attendance = Attendance(
                student_id=student.id,
                student_nim=student.nim,
                schedule_id=schedule.id,
                session_id=session_obj.id,
                session_identifier=session_obj.session_identifier,
                scanned_at=current_utc,
                status=status_value,
                latitude=latitude,
                longitude=longitude,
                distance_meters=geo_result.distance_meters,
                geolocation_status=geo_result.status,
                notes=note_text,
            )
            db.add(attendance)
            try:
                db.flush()
            except IntegrityError as exc:
                db.rollback()
                raise DuplicateAttendanceError(
                    f"Mahasiswa {student.name} ({student.nim}) sudah tercatat hadir pada sesi ini."
                ) from exc

            success_message = (
                "Presensi berhasil dicatat"
                if computed_status == AttendanceStatus.HADIR
                else f"Presensi dicatat sebagai Terlambat ({elapsed_min:.1f} menit setelah sesi dimulai)"
            )

            db.add(
                ScanAuditLog(
                    nim=student.nim,
                    schedule_id=schedule.id,
                    session_identifier=session_obj.session_identifier,
                    client_ip=client_ip[:64],
                    outcome_status=status_value,
                    error_code=None,
                    message=success_message,
                )
            )
            db.commit()
            db.refresh(attendance)

            return {
                "success": True,
                "status": status_value,
                "message": success_message,
                "data": {
                    "attendance_id": attendance.id,
                    "nim": student.nim,
                    "student_name": student.name,
                    "schedule_id": schedule.id,
                    "course_code": schedule.course.code,
                    "course_name": schedule.course.name,
                    "class_name": schedule.class_name,
                    "room": schedule.room,
                    "meeting_number": session_obj.meeting_number,
                    "session_identifier": session_obj.session_identifier,
                    "scanned_at": attendance.scanned_at.isoformat(),
                    "elapsed_minutes": elapsed_min,
                    "status": status_value,
                    "geolocation_status": geo_result.status,
                    "distance_meters": geo_result.distance_meters,
                },
            }

        except AttendanceAppError as err:
            db.rollback()
            self._log_audit(
                db,
                nim=cleaned_nim,
                schedule_id=resolved_schedule_id,
                session_identifier=resolved_session_id,
                client_ip=client_ip,
                outcome_status="ditolak",
                error_code=err.error_code,
                message=err.message,
            )
            raise

    def get_session_attendees(self, db: Session, session_identifier: str) -> dict[str, Any]:
        """Mengambil daftar mahasiswa yang sudah melakukan scan pada sesi tertentu."""
        session_obj = db.scalar(
            select(AttendanceSession)
            .options(
                joinedload(AttendanceSession.schedule)
                .joinedload(Schedule.course)
                .joinedload(Course.enrollments)
                .joinedload(Enrollment.student)
            )
            .where(AttendanceSession.session_identifier == session_identifier)
        )
        if session_obj is None:
            raise ScheduleNotFoundError(f"Sesi presensi '{session_identifier}' tidak ditemukan.")

        records = db.scalars(
            select(Attendance)
            .options(joinedload(Attendance.student))
            .where(Attendance.session_id == session_obj.id)
            .order_by(Attendance.scanned_at.asc())
        ).all()

        enrolled_count = sum(1 for e in session_obj.schedule.course.enrollments if e.is_active)
        hadir_count = sum(1 for r in records if r.status == AttendanceStatus.HADIR.value)
        terlambat_count = sum(1 for r in records if r.status == AttendanceStatus.TERLAMBAT.value)

        return {
            "session_identifier": session_obj.session_identifier,
            "meeting_number": session_obj.meeting_number,
            "course_code": session_obj.schedule.course.code,
            "course_name": session_obj.schedule.course.name,
            "enrolled_total": enrolled_count,
            "hadir_count": hadir_count,
            "terlambat_count": terlambat_count,
            "not_yet_scanned": max(0, enrolled_count - hadir_count - terlambat_count),
            "attendees": [
                {
                    "attendance_id": r.id,
                    "nim": r.student_nim,
                    "student_name": r.student.name,
                    "status": r.status,
                    "scanned_at": r.scanned_at.isoformat(),
                    "geolocation_status": r.geolocation_status,
                    "distance_meters": r.distance_meters,
                    "notes": r.notes,
                }
                for r in records
            ],
        }

    def get_student_history(self, db: Session, nim: str) -> dict[str, Any]:
        """Mengambil riwayat presensi lengkap dan ringkasan kehadiran seorang mahasiswa."""
        cleaned_nim = InputValidator.sanitize_and_validate_nim(nim)
        student = db.scalar(select(Student).where(Student.nim == cleaned_nim))
        if student is None:
            raise StudentNotFoundError(f"Mahasiswa dengan NIM '{cleaned_nim}' tidak ditemukan.")

        records = db.scalars(
            select(Attendance)
            .options(
                joinedload(Attendance.schedule).joinedload(Schedule.course),
                joinedload(Attendance.session),
            )
            .where(Attendance.student_id == student.id)
            .order_by(Attendance.scanned_at.desc())
        ).all()

        history = [
            {
                "attendance_id": r.id,
                "course_code": r.schedule.course.code,
                "course_name": r.schedule.course.name,
                "class_name": r.schedule.class_name,
                "room": r.schedule.room,
                "day_name": r.schedule.day_name,
                "meeting_number": r.session.meeting_number,
                "topic": r.session.topic,
                "session_date": r.session.session_date.isoformat(),
                "session_identifier": r.session_identifier,
                "scanned_at": r.scanned_at.isoformat(),
                "status": r.status,
                "geolocation_status": r.geolocation_status,
                "distance_meters": r.distance_meters,
                "notes": r.notes,
            }
            for r in records
        ]

        return {
            "student": {
                "id": student.id,
                "nim": student.nim,
                "name": student.name,
                "email": student.email,
                "program_studi": student.program_studi,
                "angkatan": student.angkatan,
            },
            "total_records": len(history),
            "history": history,
        }
