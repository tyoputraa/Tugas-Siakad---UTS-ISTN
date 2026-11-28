"""QR Code Generation & JWT Verification Service (PBO)."""
from __future__ import annotations

import io
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
import qrcode
from qrcode.constants import ERROR_CORRECT_M
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.config import Settings, get_settings
from app.exceptions import ExpiredTokenError, InvalidTokenError, ScheduleNotFoundError
from app.models.entities import AttendanceSession, Course, Schedule


@dataclass(frozen=True)
class GeneratedQRResult:
    """Hasil pembuatan QR Code sesi presensi lengkap dengan image bytes dan metadata."""

    session: AttendanceSession
    schedule: Schedule
    token: str
    qr_png_bytes: bytes
    valid_minutes: int
    is_today: bool


class QRCodeService:
    """
    Service PBO bertanggung jawab atas:
    - Pembuatan JWT bertanda tangan HS256 (SECRET_KEY dari environment variable)
    - Pembuatan token unik per sesi (jti + session_identifier) untuk anti-replay
    - Rendering QR Code image PNG yang dapat dipindai mahasiswa
    - Dekode dan validasi integritas serta masa berlaku token JWT
    """

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()

    @property
    def settings(self) -> Settings:
        return self._settings

    def build_qr_image(self, token: str):
        """Membuat objek gambar QR Code berukuran jelas dan mudah dipindai."""
        qr = qrcode.QRCode(
            version=None,
            error_correction=ERROR_CORRECT_M,
            box_size=10,
            border=4,
        )
        qr.add_data(token)
        qr.make(fit=True)
        return qr.make_image(fill_color="#0f172a", back_color="#ffffff")

    def render_qr_png_bytes(self, token: str) -> bytes:
        """Merender token JWT menjadi byte array PNG."""
        img = self.build_qr_image(token)
        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        return buffer.getvalue()

    def create_signed_token(
        self,
        *,
        schedule_id: int,
        valid_minutes: int = 15,
        session_identifier: str | None = None,
        token_jti: str | None = None,
        now_utc: datetime | None = None,
    ) -> tuple[str, dict[str, Any]]:
        """
        Membuat JWT (HS256) dengan payload wajib:
        - schedule_id
        - generated_at
        - expires_at
        serta claim keamanan standar: iat, exp, jti, session_id.
        """
        if valid_minutes < 1 or valid_minutes > 120:
            raise ValueError("valid_minutes harus berada di antara 1 hingga 120 menit.")

        generated_dt = (now_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
        expires_dt = generated_dt + timedelta(minutes=valid_minutes)
        jti = token_jti or uuid.uuid4().hex
        sess_id = session_identifier or f"SES-SCH{schedule_id}-{generated_dt.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6].upper()}"

        payload: dict[str, Any] = {
            "schedule_id": int(schedule_id),
            "session_id": sess_id,
            "jti": jti,
            "generated_at": generated_dt.isoformat(),
            "expires_at": expires_dt.isoformat(),
            "iat": int(generated_dt.timestamp()),
            "exp": int(expires_dt.timestamp()),
        }
        token = jwt.encode(
            payload,
            self._settings.secret_key,
            algorithm=self._settings.jwt_algorithm,
        )
        return token, payload

    def generate_attendance_qr(
        self,
        schedule_id: int,
        valid_minutes: int = 15,
        *,
        session_identifier: str | None = None,
        now_utc: datetime | None = None,
    ):
        """
        Menghasilkan pasangan (qr_image, token) sesuai spesifikasi modul Minggu 12.
        """
        token, _payload = self.create_signed_token(
            schedule_id=schedule_id,
            valid_minutes=valid_minutes,
            session_identifier=session_identifier,
            now_utc=now_utc,
        )
        qr_image = self.build_qr_image(token)
        return qr_image, token

    def decode_and_verify_token(
        self, token: str, *, now_utc: datetime | None = None
    ) -> dict[str, Any]:
        """Memverifikasi tanda tangan HS256, struktur payload, dan masa berlaku JWT."""
        try:
            # Jika now_utc custom disediakan (misal pada unit test simulasi waktu),
            # verifikasi signature terlebih dahulu lalu cek exp secara konsisten terhadap now_utc.
            verify_exp = now_utc is None
            payload = jwt.decode(
                token,
                self._settings.secret_key,
                algorithms=[self._settings.jwt_algorithm],
                options={
                    "verify_exp": verify_exp,
                    "require": ["schedule_id", "generated_at", "expires_at", "exp", "iat"],
                },
            )
        except jwt.ExpiredSignatureError as exc:
            raise ExpiredTokenError(
                "QR Code sudah kedaluwarsa. Minta dosen untuk membuat QR Code sesi baru."
            ) from exc
        except jwt.InvalidTokenError as exc:
            raise InvalidTokenError(
                "QR Code tidak valid atau tanda tangan JWT gagal diverifikasi."
            ) from exc

        if now_utc is not None:
            current_ts = now_utc.astimezone(timezone.utc).timestamp()
            if current_ts > float(payload["exp"]):
                raise ExpiredTokenError(
                    "QR Code sudah kedaluwarsa. Minta dosen untuk membuat QR Code sesi baru."
                )

        if not isinstance(payload.get("schedule_id"), int):
            raise InvalidTokenError("Payload schedule_id pada QR Code tidak valid.")

        if not payload.get("jti") or not payload.get("session_id"):
            raise InvalidTokenError("Token QR tidak memiliki identitas sesi unik yang sah.")

        return payload

    def create_or_rotate_session_qr(
        self,
        db: Session,
        schedule_id: int,
        *,
        valid_minutes: int | None = None,
        meeting_number: int | None = None,
        topic: str = "Pertemuan Reguler",
        rotate_existing: bool = False,
        now_utc: datetime | None = None,
    ) -> GeneratedQRResult:
        """
        Membuat sesi presensi baru atau merotasi token QR pada sesi aktif hari ini.
        - Mode baru (default): menonaktifkan sesi aktif sebelumnya untuk jadwal yang sama
          agar token lama tidak bisa dipakai ulang (anti-replay), lalu membuat sesi & token baru.
        - Mode rotasi (`rotate_existing=True`): mempertahankan `session_started_at` dan
          `session_identifier` pertemuan aktif hari ini sambil mengganti `active_token_jti`
          dengan token baru (valid 15 menit lagi), sehingga mahasiswa yang scan menit 16-30
          tercatat 'terlambat' dan token lama tetap ditolak!
        """
        effective_valid_minutes = (
            valid_minutes if valid_minutes is not None else self._settings.qr_default_valid_minutes
        )

        schedule = db.scalar(
            select(Schedule)
            .options(joinedload(Schedule.course).joinedload(Course.lecturer))
            .where(Schedule.id == schedule_id)
        )
        if schedule is None or not schedule.is_active:
            raise ScheduleNotFoundError(
                f"Jadwal kuliah dengan ID {schedule_id} tidak ditemukan atau tidak aktif."
            )

        current_utc = (now_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
        current_local = current_utc.astimezone(self._settings.timezone)
        today_date = current_local.date()
        is_today = schedule.is_scheduled_on(current_local)

        existing_active = db.scalar(
            select(AttendanceSession)
            .where(
                AttendanceSession.schedule_id == schedule.id,
                AttendanceSession.session_date == today_date,
                AttendanceSession.is_active.is_(True),
            )
            .order_by(AttendanceSession.id.desc())
        )

        if rotate_existing and existing_active is not None:
            new_jti = uuid.uuid4().hex
            token, payload = self.create_signed_token(
                schedule_id=schedule.id,
                valid_minutes=effective_valid_minutes,
                session_identifier=existing_active.session_identifier,
                token_jti=new_jti,
                now_utc=current_utc,
            )
            existing_active.active_token_jti = payload["jti"]
            existing_active.active_token = token
            existing_active.qr_generated_at = datetime.fromisoformat(payload["generated_at"])
            existing_active.qr_expires_at = datetime.fromisoformat(payload["expires_at"])
            if topic and topic != "Pertemuan Reguler":
                existing_active.topic = topic
            db.commit()
            db.refresh(existing_active)
            session_obj = existing_active
        else:
            # Nonaktifkan seluruh sesi aktif sebelumnya untuk jadwal ini (pencegahan replay)
            prev_active_sessions = db.scalars(
                select(AttendanceSession).where(
                    AttendanceSession.schedule_id == schedule.id,
                    AttendanceSession.is_active.is_(True),
                )
            ).all()
            for prev in prev_active_sessions:
                prev.is_active = False

            if meeting_number is None:
                max_meeting = db.scalar(
                    select(func.max(AttendanceSession.meeting_number)).where(
                        AttendanceSession.schedule_id == schedule.id
                    )
                )
                meeting_number = (max_meeting or 0) + 1

            session_identifier = (
                f"SES-{schedule.course.code}-P{meeting_number:02d}-"
                f"{today_date.strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
            )
            token, payload = self.create_signed_token(
                schedule_id=schedule.id,
                valid_minutes=effective_valid_minutes,
                session_identifier=session_identifier,
                now_utc=current_utc,
            )

            generated_dt = datetime.fromisoformat(payload["generated_at"])
            expires_dt = datetime.fromisoformat(payload["expires_at"])

            session_obj = AttendanceSession(
                session_identifier=session_identifier,
                schedule_id=schedule.id,
                meeting_number=meeting_number,
                session_date=today_date,
                topic=topic.strip() or f"Pertemuan {meeting_number}",
                active_token_jti=payload["jti"],
                active_token=token,
                session_started_at=generated_dt,
                qr_generated_at=generated_dt,
                qr_expires_at=expires_dt,
                present_window_minutes=self._settings.attendance_present_window_minutes,
                late_window_minutes=self._settings.attendance_late_window_minutes,
                is_active=True,
            )
            db.add(session_obj)
            db.commit()
            db.refresh(session_obj)

        qr_bytes = self.render_qr_png_bytes(session_obj.active_token)
        return GeneratedQRResult(
            session=session_obj,
            schedule=schedule,
            token=session_obj.active_token,
            qr_png_bytes=qr_bytes,
            valid_minutes=effective_valid_minutes,
            is_today=is_today,
        )

    def get_session_qr_png(self, db: Session, session_identifier: str) -> tuple[AttendanceSession, bytes]:
        """Mengambil ulang gambar QR PNG dari sesi yang sudah tersimpan."""
        session_obj = db.scalar(
            select(AttendanceSession)
            .options(joinedload(AttendanceSession.schedule).joinedload(Schedule.course))
            .where(AttendanceSession.session_identifier == session_identifier)
        )
        if session_obj is None:
            raise ScheduleNotFoundError(f"Sesi presensi '{session_identifier}' tidak ditemukan.")
        return session_obj, self.render_qr_png_bytes(session_obj.active_token)

    def serialize_session(
        self,
        session_obj: AttendanceSession,
        schedule: Schedule,
        *,
        now_utc: datetime | None = None,
    ) -> dict[str, Any]:
        """Mengubah entitas AttendanceSession menjadi dict metadata siap kirim ke frontend."""
        current_utc = (now_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
        expires_utc = (
            session_obj.qr_expires_at.replace(tzinfo=timezone.utc)
            if session_obj.qr_expires_at.tzinfo is None
            else session_obj.qr_expires_at.astimezone(timezone.utc)
        )
        generated_utc = (
            session_obj.qr_generated_at.replace(tzinfo=timezone.utc)
            if session_obj.qr_generated_at.tzinfo is None
            else session_obj.qr_generated_at.astimezone(timezone.utc)
        )
        started_utc = (
            session_obj.session_started_at.replace(tzinfo=timezone.utc)
            if session_obj.session_started_at.tzinfo is None
            else session_obj.session_started_at.astimezone(timezone.utc)
        )
        remaining = max(0, int((expires_utc - current_utc).total_seconds()))
        valid_minutes = max(1, int(round((expires_utc - generated_utc).total_seconds() / 60.0)))
        current_local = current_utc.astimezone(self._settings.timezone)

        return {
            "session_id": session_obj.id,
            "session_identifier": session_obj.session_identifier,
            "schedule_id": schedule.id,
            "course_id": schedule.course.id,
            "course_code": schedule.course.code,
            "course_name": schedule.course.name,
            "class_name": schedule.class_name,
            "lecturer_name": schedule.course.lecturer.name,
            "room": schedule.room,
            "day_name": schedule.day_name,
            "time_range": schedule.time_range,
            "is_today": schedule.is_scheduled_on(current_local),
            "meeting_number": session_obj.meeting_number,
            "topic": session_obj.topic,
            "token": session_obj.active_token,
            "generated_at": generated_utc.isoformat(),
            "expires_at": expires_utc.isoformat(),
            "session_started_at": started_utc.isoformat(),
            "present_window_minutes": session_obj.present_window_minutes,
            "late_window_minutes": session_obj.late_window_minutes,
            "valid_minutes": valid_minutes,
            "is_active": session_obj.is_active and remaining > 0,
            "is_expired": remaining <= 0,
            "remaining_seconds": remaining,
            "qr_image_url": f"/attendance/qr/{schedule.id}?session_id={session_obj.session_identifier}",
        }


def generate_attendance_qr(schedule_id: int, valid_minutes: int = 15):
    """
    Fungsi top-level sesuai instruksi Minggu 12:
    generate_attendance_qr(schedule_id, valid_minutes=15) -> (qr_image, token)
    """
    service = QRCodeService()
    return service.generate_attendance_qr(schedule_id=schedule_id, valid_minutes=valid_minutes)
