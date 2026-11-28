"""Pydantic schemas untuk request dan response API."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class AttendanceScanRequest(BaseModel):
    """Payload untuk POST /attendance/scan."""

    token: str = Field(..., min_length=10, description="JWT token hasil scan QR Code")
    nim: str = Field(..., min_length=4, max_length=20, description="NIM mahasiswa")
    schedule_id: int | None = Field(
        default=None,
        description="Opsional: ID jadwal kelas yang dipilih untuk validasi lintas sesi",
    )
    session_identifier: str | None = Field(
        default=None,
        description="Opsional: Identifier sesi untuk memastikan token tidak dipakai di sesi lain",
    )
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)


class AttendanceScanResponse(BaseModel):
    """Response JSON terstruktur dari POST /attendance/scan."""

    success: bool
    status: str
    message: str
    data: dict[str, Any] | None = None


class GenerateQRSessionRequest(BaseModel):
    """Payload opsional saat dosen membuat atau merotasi sesi QR."""

    schedule_id: int
    valid_minutes: int = Field(default=15, ge=1, le=60)
    meeting_number: int | None = Field(default=None, ge=1, le=32)
    topic: str = Field(default="Pertemuan Reguler", max_length=200)
    rotate_existing: bool = Field(
        default=False,
        description="Jika True, rotasi token unik pada sesi hari ini tanpa mereset session_started_at",
    )


class AttendanceRecordInput(BaseModel):
    """Satu record presensi sebagai input JSON array untuk AI Attendance Analyzer."""

    nim: str
    student_name: str | None = None
    course_code: str | None = None
    course_name: str | None = None
    schedule_id: int | None = None
    day_of_week: str | int | None = None
    start_time: str | None = None
    status: str
    date: str | None = None
    session_identifier: str | None = None


class AIInsightsAnalyzeRequest(BaseModel):
    """Payload untuk POST /api/insights/analyze."""

    attendance_records: list[dict[str, Any]] = Field(
        ..., description="JSON array data presensi aktual untuk dianalisis"
    )
    min_attendance_percentage: float = Field(default=75.0, ge=0.0, le=100.0)


class SessionMetadataResponse(BaseModel):
    """Metadata sesi QR Code yang ditampilkan di halaman dosen."""

    session_id: int
    session_identifier: str
    schedule_id: int
    course_code: str
    course_name: str
    class_name: str
    lecturer_name: str
    room: str
    day_name: str
    time_range: str
    meeting_number: int
    topic: str
    token: str
    generated_at: datetime
    expires_at: datetime
    session_started_at: datetime
    present_window_minutes: int
    late_window_minutes: int
    valid_minutes: int
    is_active: bool
    qr_image_url: str
    remaining_seconds: int
