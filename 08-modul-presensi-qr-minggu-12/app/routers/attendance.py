"""Router REST API untuk QR Generation, Attendance Scan, Laporan, Export Excel, dan AI Insights."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.database import get_db
from app.exceptions import ScheduleNotFoundError
from app.models.entities import AttendanceSession, Course, Enrollment, Schedule, Student
from app.schemas import (
    AIInsightsAnalyzeRequest,
    AttendanceScanRequest,
    GenerateQRSessionRequest,
)
from app.security import RateLimiter
from app.services.ai_analyzer_service import AttendanceAnalyzer
from app.services.attendance_service import AttendanceService
from app.services.qr_code_service import QRCodeService
from app.services.report_service import AttendanceReportService

router = APIRouter()

_settings = get_settings()
scan_rate_limiter = RateLimiter(
    max_requests=_settings.rate_limit_max_requests,
    window_seconds=_settings.rate_limit_window_seconds,
)


def _extract_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


# ==============================================================================
# 1. ENDPOINT UTAMA SESUAI SPESIFIKASI MINGGU 12
# ==============================================================================


@router.get(
    "/attendance/qr/{schedule_id}",
    tags=["QR Attendance"],
    summary="Generate atau ambil QR Code image (PNG) berisi JWT HS256 untuk sesi kuliah",
)
def get_attendance_qr_image(
    schedule_id: int,
    valid_minutes: int = Query(default=15, ge=1, le=60),
    meeting_number: int | None = Query(default=None, ge=1, le=32),
    topic: str = Query(default="Pertemuan Reguler", max_length=200),
    rotate_existing: bool = Query(default=False),
    session_id: str | None = Query(
        default=None,
        description="Opsional: ambil gambar QR dari session_identifier yang sudah ada tanpa membuat sesi baru",
    ),
    db: Session = Depends(get_db),
) -> Response:
    qr_service = QRCodeService()

    if session_id:
        sess_obj, png_bytes = qr_service.get_session_qr_png(db, session_id)
        if sess_obj.schedule_id != schedule_id:
            raise ScheduleNotFoundError(
                f"Sesi '{session_id}' tidak cocok dengan jadwal kuliah ID {schedule_id}."
            )
        now_local = datetime.now(timezone.utc).astimezone(qr_service.settings.timezone)
        headers = {
            "X-Session-Id": sess_obj.session_identifier,
            "X-Schedule-Id": str(sess_obj.schedule_id),
            "X-Attendance-Token": sess_obj.active_token,
            "X-Generated-At": sess_obj.qr_generated_at.isoformat(),
            "X-Expires-At": sess_obj.qr_expires_at.isoformat(),
            "X-Session-Started-At": sess_obj.session_started_at.isoformat(),
            "X-Meeting-Number": str(sess_obj.meeting_number),
            "X-Is-Today": str(sess_obj.schedule.is_scheduled_on(now_local)).lower(),
            "Cache-Control": "no-store",
        }
        return Response(content=png_bytes, media_type="image/png", headers=headers)

    result = qr_service.create_or_rotate_session_qr(
        db,
        schedule_id=schedule_id,
        valid_minutes=valid_minutes,
        meeting_number=meeting_number,
        topic=topic,
        rotate_existing=rotate_existing,
    )
    headers = {
        "X-Session-Id": result.session.session_identifier,
        "X-Schedule-Id": str(result.schedule.id),
        "X-Attendance-Token": result.token,
        "X-Generated-At": result.session.qr_generated_at.isoformat(),
        "X-Expires-At": result.session.qr_expires_at.isoformat(),
        "X-Session-Started-At": result.session.session_started_at.isoformat(),
        "X-Meeting-Number": str(result.session.meeting_number),
        "X-Valid-Minutes": str(result.valid_minutes),
        "X-Is-Today": str(result.is_today).lower(),
        "Cache-Control": "no-store",
    }
    return Response(content=result.qr_png_bytes, media_type="image/png", headers=headers)


@router.post(
    "/attendance/scan",
    tags=["QR Attendance"],
    summary="Catat presensi mahasiswa melalui token JWT QR Code",
)
def scan_attendance_qr(
    payload: AttendanceScanRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> JSONResponse:
    client_ip = _extract_client_ip(request)
    # Rate limiting berdasarkan IP untuk mencegah spam scan
    rate_info = scan_rate_limiter.check_and_consume(f"scan:{client_ip}")

    service = AttendanceService()
    result = service.record_scan(
        db,
        token=payload.token,
        nim=payload.nim,
        client_ip=client_ip,
        expected_schedule_id=payload.schedule_id,
        expected_session_identifier=payload.session_identifier,
        latitude=payload.latitude,
        longitude=payload.longitude,
    )
    return JSONResponse(
        status_code=200,
        content=result,
        headers={
            "X-RateLimit-Limit": str(rate_info.limit),
            "X-RateLimit-Remaining": str(rate_info.remaining),
            "X-RateLimit-Reset": str(rate_info.reset_after_seconds),
        },
    )


# ==============================================================================
# 2. API MANAJEMEN SESI QR, JADWAL, MAHASISWA & DASHBOARD
# ==============================================================================


@router.get("/api/dashboard", tags=["Dashboard"])
def get_dashboard(db: Session = Depends(get_db)) -> dict[str, Any]:
    return AttendanceReportService().get_dashboard_summary(db)


@router.get("/api/schedules", tags=["Master Data"])
def list_schedules(
    course_id: int | None = Query(default=None),
    day_of_week: int | None = Query(default=None, ge=0, le=6),
    only_today: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    settings = get_settings()
    now_local = datetime.now(timezone.utc).astimezone(settings.timezone)

    stmt = (
        select(Schedule)
        .options(
            joinedload(Schedule.course).joinedload(Course.lecturer),
            joinedload(Schedule.course).joinedload(Course.enrollments),
        )
        .where(Schedule.is_active.is_(True))
        .order_by(Schedule.day_of_week.asc(), Schedule.start_time.asc())
    )
    if course_id is not None:
        stmt = stmt.where(Schedule.course_id == course_id)
    if day_of_week is not None:
        stmt = stmt.where(Schedule.day_of_week == day_of_week)

    schedules = db.scalars(stmt).unique().all()
    items = []
    for sch in schedules:
        is_today = sch.is_scheduled_on(now_local)
        if only_today and not is_today:
            continue
        enrolled_count = sum(1 for e in sch.course.enrollments if e.is_active)
        items.append(
            {
                "id": sch.id,
                "course_id": sch.course.id,
                "course_code": sch.course.code,
                "course_name": sch.course.name,
                "sks": sch.course.sks,
                "semester": sch.course.semester,
                "lecturer_name": sch.course.lecturer.name,
                "class_name": sch.class_name,
                "day_of_week": sch.day_of_week,
                "day_name": sch.day_name,
                "start_time": sch.start_time,
                "end_time": sch.end_time,
                "time_range": sch.time_range,
                "room": sch.room,
                "latitude": sch.latitude,
                "longitude": sch.longitude,
                "geofence_radius_meters": sch.geofence_radius_meters,
                "require_geolocation": sch.require_geolocation,
                "enrolled_count": enrolled_count,
                "is_today": is_today,
            }
        )
    return {"today_weekday": now_local.weekday(), "schedules": items}


@router.get("/api/courses", tags=["Master Data"])
def list_courses(db: Session = Depends(get_db)) -> dict[str, Any]:
    courses = db.scalars(
        select(Course)
        .options(joinedload(Course.lecturer), joinedload(Course.enrollments))
        .order_by(Course.code.asc())
    ).unique().all()
    return {
        "courses": [
            {
                "id": c.id,
                "code": c.code,
                "name": c.name,
                "sks": c.sks,
                "semester": c.semester,
                "lecturer_name": c.lecturer.name,
                "enrolled_count": sum(1 for e in c.enrollments if e.is_active),
            }
            for c in courses
        ]
    }


@router.get("/api/students", tags=["Master Data"])
def list_students(db: Session = Depends(get_db)) -> dict[str, Any]:
    students = db.scalars(
        select(Student)
        .options(joinedload(Student.enrollments).joinedload(Enrollment.course))
        .where(Student.is_active.is_(True))
        .order_by(Student.nim.asc())
    ).unique().all()
    return {
        "students": [
            {
                "id": s.id,
                "nim": s.nim,
                "name": s.name,
                "email": s.email,
                "program_studi": s.program_studi,
                "angkatan": s.angkatan,
                "enrolled_courses": [
                    {"course_id": e.course.id, "course_code": e.course.code, "course_name": e.course.name}
                    for e in s.enrollments
                    if e.is_active
                ],
            }
            for s in students
        ]
    }


@router.post("/api/attendance/qr/generate", tags=["QR Attendance"])
def generate_qr_session_metadata(
    body: GenerateQRSessionRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    qr_service = QRCodeService()
    result = qr_service.create_or_rotate_session_qr(
        db,
        schedule_id=body.schedule_id,
        valid_minutes=body.valid_minutes,
        meeting_number=body.meeting_number,
        topic=body.topic,
        rotate_existing=body.rotate_existing,
    )
    return {
        "success": True,
        "message": (
            "Token QR sesi berhasil diperbarui (anti-replay)."
            if body.rotate_existing
            else "QR Code sesi presensi berhasil dibuat."
        ),
        "session": qr_service.serialize_session(result.session, result.schedule),
    }


@router.get("/api/sessions", tags=["QR Attendance"])
def list_sessions(
    schedule_id: int | None = Query(default=None),
    only_active: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    qr_service = QRCodeService()
    stmt = (
        select(AttendanceSession)
        .options(
            joinedload(AttendanceSession.schedule)
            .joinedload(Schedule.course)
            .joinedload(Course.lecturer)
        )
        .order_by(AttendanceSession.qr_generated_at.desc())
    )
    if schedule_id is not None:
        stmt = stmt.where(AttendanceSession.schedule_id == schedule_id)
    if only_active:
        stmt = stmt.where(AttendanceSession.is_active.is_(True))

    sessions = db.scalars(stmt.limit(50)).all()
    serialized = [qr_service.serialize_session(s, s.schedule) for s in sessions]
    if only_active:
        serialized = [s for s in serialized if s["is_active"]]
    return {"sessions": serialized}


@router.get("/api/sessions/{session_identifier}/attendees", tags=["QR Attendance"])
def get_session_attendees(session_identifier: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    return AttendanceService().get_session_attendees(db, session_identifier)


@router.post("/api/sessions/{session_identifier}/close", tags=["QR Attendance"])
def close_session(session_identifier: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    sess = db.scalar(
        select(AttendanceSession).where(AttendanceSession.session_identifier == session_identifier)
    )
    if sess is None:
        raise ScheduleNotFoundError(f"Sesi presensi '{session_identifier}' tidak ditemukan.")
    sess.is_active = False
    db.commit()
    return {"success": True, "message": f"Sesi {session_identifier} berhasil ditutup."}


@router.get("/api/students/{nim}/history", tags=["Student Attendance"])
def get_student_history(nim: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    att_service = AttendanceService()
    report_service = AttendanceReportService()
    history_data = att_service.get_student_history(db, nim)
    course_summary = report_service.get_student_reports(db, nim=nim)
    history_data["course_summary"] = course_summary
    return history_data


# ==============================================================================
# 3. ATTENDANCE REPORT & EXPORT EXCEL
# ==============================================================================


@router.get("/api/reports/students", tags=["Reports"])
def report_per_student(
    nim: str | None = Query(default=None),
    course_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    service = AttendanceReportService()
    rows = service.get_student_reports(db, nim=nim, course_id=course_id)
    return {
        "min_threshold_percentage": service.min_percentage,
        "total_rows": len(rows),
        "warning_count": sum(1 for r in rows if r["is_warning"]),
        "records": rows,
    }


@router.get("/api/reports/courses", tags=["Reports"])
def report_all_courses(db: Session = Depends(get_db)) -> dict[str, Any]:
    service = AttendanceReportService()
    return {
        "min_threshold_percentage": service.min_percentage,
        "courses": service.get_all_course_reports(db),
    }


@router.get("/api/reports/courses/{course_id}", tags=["Reports"])
def report_single_course(course_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    return AttendanceReportService().get_course_report(db, course_id)


@router.get("/api/reports/export/excel", tags=["Reports"])
def export_report_excel(
    course_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
) -> Response:
    xlsx_bytes, filename = AttendanceReportService().export_to_excel(db, course_id=course_id)
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )


# ==============================================================================
# 4. AI ATTENDANCE INSIGHTS
# ==============================================================================


@router.get("/api/insights", tags=["AI Insights"])
def get_live_ai_insights(
    course_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    analyzer = AttendanceAnalyzer()
    records = analyzer.build_records_from_db(db, course_id=course_id)
    analysis = analyzer.analyze(records)
    analysis["source"] = "database_actual"
    analysis["course_id_filter"] = course_id
    return analysis


@router.get("/api/insights/records", tags=["AI Insights"])
def get_actual_attendance_records_json(
    course_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Menyediakan JSON array attendance_records aktual untuk simulasi/uji analyzer."""
    analyzer = AttendanceAnalyzer()
    records = analyzer.build_records_from_db(db, course_id=course_id)
    return {"total_records": len(records), "attendance_records": records}


@router.post("/api/insights/analyze", tags=["AI Insights"])
def analyze_custom_attendance_records(body: AIInsightsAnalyzeRequest) -> dict[str, Any]:
    analyzer = AttendanceAnalyzer()
    result = analyzer.analyze(
        body.attendance_records,
        min_threshold=body.min_attendance_percentage,
    )
    result["source"] = "custom_json_input"
    return result
