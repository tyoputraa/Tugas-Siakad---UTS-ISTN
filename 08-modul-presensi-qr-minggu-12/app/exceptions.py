"""Hirarki exception domain berorientasi objek untuk modul presensi QR Code."""
from __future__ import annotations

from typing import Any


class AttendanceAppError(Exception):
    """Base exception untuk seluruh kesalahan bisnis pada aplikasi presensi."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int = 400,
        error_code: str = "ATTENDANCE_ERROR",
        attendance_status: str = "ditolak",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        self.attendance_status = attendance_status
        self.details = details or {}

    def to_response_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "success": False,
            "status": self.attendance_status,
            "error_code": self.error_code,
            "message": self.message,
        }
        if self.details:
            payload["details"] = self.details
        return payload


class ValidationInputError(AttendanceAppError):
    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(
            message, status_code=422, error_code="INVALID_INPUT", details=details
        )


class InvalidTokenError(AttendanceAppError):
    def __init__(self, message: str = "QR Code tidak valid atau token rusak.") -> None:
        super().__init__(message, status_code=400, error_code="INVALID_TOKEN")


class ExpiredTokenError(AttendanceAppError):
    def __init__(self, message: str = "QR Code sudah kedaluwarsa (melebihi masa berlaku).") -> None:
        super().__init__(message, status_code=400, error_code="TOKEN_EXPIRED")


class ReplayAttackError(AttendanceAppError):
    def __init__(
        self,
        message: str = "Token QR sudah tidak aktif atau telah digantikan oleh sesi baru (anti-replay).",
    ) -> None:
        super().__init__(message, status_code=403, error_code="REPLAY_OR_REVOKED_TOKEN")


class SessionMismatchError(AttendanceAppError):
    def __init__(
        self,
        message: str = "Token QR tidak cocok dengan jadwal kuliah atau sesi presensi yang dimaksud.",
    ) -> None:
        super().__init__(message, status_code=403, error_code="SESSION_MISMATCH")


class ScheduleNotFoundError(AttendanceAppError):
    def __init__(self, message: str = "Jadwal kuliah tidak ditemukan.") -> None:
        super().__init__(message, status_code=404, error_code="SCHEDULE_NOT_FOUND")


class ScheduleNotTodayError(AttendanceAppError):
    def __init__(
        self,
        message: str = "Jadwal kuliah ini tidak berlangsung pada hari ini.",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            message, status_code=400, error_code="SCHEDULE_NOT_TODAY", details=details
        )


class StudentNotFoundError(AttendanceAppError):
    def __init__(self, message: str = "Mahasiswa dengan NIM tersebut tidak ditemukan.") -> None:
        super().__init__(message, status_code=404, error_code="STUDENT_NOT_FOUND")


class NotEnrolledError(AttendanceAppError):
    def __init__(
        self,
        message: str = "Mahasiswa tidak terdaftar pada mata kuliah untuk jadwal ini.",
    ) -> None:
        super().__init__(message, status_code=403, error_code="STUDENT_NOT_ENROLLED")


class DuplicateAttendanceError(AttendanceAppError):
    def __init__(
        self,
        message: str = "Presensi duplikat ditolak: Anda sudah melakukan presensi pada sesi ini.",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            message, status_code=409, error_code="DUPLICATE_ATTENDANCE", details=details
        )


class OutsideTimeWindowError(AttendanceAppError):
    def __init__(
        self,
        message: str = "Presensi ditolak karena berada di luar batas waktu yang diizinkan (maksimal 30 menit).",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            message, status_code=400, error_code="OUTSIDE_TIME_WINDOW", details=details
        )


class GeolocationOutOfRangeError(AttendanceAppError):
    def __init__(
        self,
        message: str = "Lokasi Anda berada di luar radius ruangan kuliah yang diizinkan.",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            message, status_code=403, error_code="GEOLOCATION_OUT_OF_RANGE", details=details
        )


class RateLimitExceededError(AttendanceAppError):
    def __init__(
        self,
        retry_after: int,
        message: str = "Terlalu banyak permintaan presensi. Silakan coba lagi beberapa saat.",
    ) -> None:
        super().__init__(
            message,
            status_code=429,
            error_code="RATE_LIMIT_EXCEEDED",
            details={"retry_after_seconds": retry_after},
        )
        self.retry_after = retry_after
