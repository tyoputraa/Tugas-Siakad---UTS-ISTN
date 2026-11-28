"""Suite pengujian komprehensif Sistem Presensi Mahasiswa Berbasis QR Code (PBO Minggu 12)."""
from __future__ import annotations

import io
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.config import get_settings
from app.database import Base, get_db
from app.main import create_app
from app.models.entities import Attendance, AttendanceSession, Course, Schedule
from app.routers.attendance import scan_rate_limiter
from app.seed import seed_demo_data
from app.services.attendance_service import AttendanceService
from app.services.qr_code_service import QRCodeService, generate_attendance_qr


@pytest.fixture()
def test_context(tmp_path):
    """Membuat database SQLite terisolasi per test dengan data demo lengkap."""
    db_file = tmp_path / "test_presensi.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    Base.metadata.create_all(bind=engine)

    with TestingSessionLocal() as db:
        seed_demo_data(db)

    app = create_app()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    scan_rate_limiter.configure(max_requests=50, window_seconds=60)
    scan_rate_limiter.reset()

    with TestClient(app) as client:
        yield client, TestingSessionLocal

    scan_rate_limiter.reset()
    engine.dispose()


def _get_schedule_by_course_code(session_factory, code: str) -> Schedule:
    with session_factory() as db:
        return db.scalar(
            select(Schedule)
            .join(Course, Schedule.course_id == Course.id)
            .where(Course.code == code)
        )


def test_generate_attendance_qr_function_and_jwt_payload():
    """Fungsi generate_attendance_qr(schedule_id, valid_minutes=15) menghasilkan QR image + JWT HS256 valid."""
    qr_img, token = generate_attendance_qr(schedule_id=1, valid_minutes=15)
    assert qr_img is not None
    assert isinstance(token, str) and token.count(".") == 2

    settings = get_settings()
    decoded = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
    assert decoded["schedule_id"] == 1
    assert "generated_at" in decoded
    assert "expires_at" in decoded
    assert "jti" in decoded
    assert "session_id" in decoded
    assert decoded["exp"] - decoded["iat"] == 15 * 60


def test_get_qr_endpoint_returns_png_and_unique_tokens(test_context):
    """GET /attendance/qr/{schedule_id} mengembalikan PNG QR valid dan token unik per sesi."""
    client, session_factory = test_context
    sch_if301 = _get_schedule_by_course_code(session_factory, "IF301")

    r1 = client.get(f"/attendance/qr/{sch_if301.id}")
    assert r1.status_code == 200
    assert r1.headers["content-type"] == "image/png"
    assert r1.content[:8] == b"\x89PNG\r\n\x1a\n"
    token1 = r1.headers["x-attendance-token"]
    sess1 = r1.headers["x-session-id"]

    r2 = client.get(f"/attendance/qr/{sch_if301.id}")
    assert r2.status_code == 200
    assert r2.content[:8] == b"\x89PNG\r\n\x1a\n"
    token2 = r2.headers["x-attendance-token"]
    sess2 = r2.headers["x-session-id"]

    assert token1 != token2
    assert sess1 != sess2


def test_scan_hadir_duplicate_and_replay_prevention(test_context):
    """Scan tepat waktu tercatat 'hadir', scan ganda ditolak (409), dan token lama ditolak (anti-replay)."""
    client, session_factory = test_context
    sch_if301 = _get_schedule_by_course_code(session_factory, "IF301")

    # Buat sesi pertama
    r_old = client.get(f"/attendance/qr/{sch_if301.id}")
    old_token = r_old.headers["x-attendance-token"]

    # Buat sesi baru -> token lama harus otomatis nonaktif (anti-replay)
    r_new = client.get(f"/attendance/qr/{sch_if301.id}")
    active_token = r_new.headers["x-attendance-token"]

    # Uji replay token lama
    replay_res = client.post("/attendance/scan", json={"token": old_token, "nim": "2024001"})
    assert replay_res.status_code == 403
    assert replay_res.json()["status"] == "ditolak"
    assert replay_res.json()["error_code"] == "REPLAY_OR_REVOKED_TOKEN"

    # Scan valid oleh mahasiswa terdaftar (2024001 terdaftar di IF301)
    ok_res = client.post("/attendance/scan", json={"token": active_token, "nim": "2024001"})
    assert ok_res.status_code == 200
    body = ok_res.json()
    assert body["success"] is True
    assert body["status"] == "hadir"
    assert body["data"]["nim"] == "2024001"
    assert body["data"]["schedule_id"] == sch_if301.id

    # Presensi ganda harus ditolak
    dup_res = client.post("/attendance/scan", json={"token": active_token, "nim": "2024001"})
    assert dup_res.status_code == 409
    assert dup_res.json()["success"] is False
    assert dup_res.json()["status"] == "ditolak"
    assert dup_res.json()["error_code"] == "DUPLICATE_ATTENDANCE"


def test_enrollment_and_cross_class_validation(test_context):
    """Mahasiswa yang tidak terdaftar di MK ditolak, dan token yang dipakai untuk kelas lain ditolak."""
    client, session_factory = test_context
    sch_if301 = _get_schedule_by_course_code(session_factory, "IF301")
    sch_if302 = _get_schedule_by_course_code(session_factory, "IF302")

    r_qr = client.get(f"/attendance/qr/{sch_if301.id}")
    token_if301 = r_qr.headers["x-attendance-token"]

    # 2024009 tidak terdaftar di IF301 (hanya terdaftar di IF302/IF304/IF305)
    not_enrolled = client.post("/attendance/scan", json={"token": token_if301, "nim": "2024009"})
    assert not_enrolled.status_code == 403
    assert not_enrolled.json()["status"] == "ditolak"
    assert not_enrolled.json()["error_code"] == "STUDENT_NOT_ENROLLED"

    # Token IF301 dicoba dikirim dengan konteks kelas IF302
    wrong_class = client.post(
        "/attendance/scan",
        json={"token": token_if301, "nim": "2024005", "schedule_id": sch_if302.id},
    )
    assert wrong_class.status_code == 403
    assert wrong_class.json()["error_code"] == "SESSION_MISMATCH"


def test_expired_and_invalid_qr_rejected(test_context):
    """QR expired dan QR dengan token/signature tidak valid ditolak sistem."""
    client, session_factory = test_context
    sch_if301 = _get_schedule_by_course_code(session_factory, "IF301")
    settings = get_settings()

    # Token rusak / signature salah
    bad_token = jwt.encode(
        {
            "schedule_id": sch_if301.id,
            "session_id": "SES-FAKE",
            "jti": "fake-jti",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "expires_at": (datetime.now(timezone.utc) + timedelta(minutes=15)).isoformat(),
            "iat": int(datetime.now(timezone.utc).timestamp()),
            "exp": int((datetime.now(timezone.utc) + timedelta(minutes=15)).timestamp()),
        },
        "wrong-secret-key-not-matching-server",
        algorithm="HS256",
    )
    bad_res = client.post("/attendance/scan", json={"token": bad_token, "nim": "2024001"})
    assert bad_res.status_code == 400
    assert bad_res.json()["error_code"] == "INVALID_TOKEN"

    # Token expired (exp 5 menit yang lalu)
    past = datetime.now(timezone.utc) - timedelta(minutes=20)
    past_exp = past + timedelta(minutes=15)
    exp_token = jwt.encode(
        {
            "schedule_id": sch_if301.id,
            "session_id": "SES-EXPIRED",
            "jti": "exp-jti",
            "generated_at": past.isoformat(),
            "expires_at": past_exp.isoformat(),
            "iat": int(past.timestamp()),
            "exp": int(past_exp.timestamp()),
        },
        settings.secret_key,
        algorithm="HS256",
    )
    exp_res = client.post("/attendance/scan", json={"token": exp_token, "nim": "2024001"})
    assert exp_res.status_code == 400
    assert exp_res.json()["status"] == "ditolak"
    assert exp_res.json()["error_code"] == "TOKEN_EXPIRED"


def test_schedule_not_today_validation(test_context):
    """Scan pada jadwal yang tidak berlangsung hari ini ditolak."""
    client, session_factory = test_context
    sch_if304 = _get_schedule_by_course_code(session_factory, "IF304")

    r_qr = client.get(f"/attendance/qr/{sch_if304.id}")
    assert r_qr.status_code == 200
    assert r_qr.headers["x-is-today"] == "false"
    token = r_qr.headers["x-attendance-token"]

    res = client.post("/attendance/scan", json={"token": token, "nim": "2024003"})
    assert res.status_code == 400
    assert res.json()["status"] == "ditolak"
    assert res.json()["error_code"] == "SCHEDULE_NOT_TODAY"


def test_late_and_outside_window_status_rules(test_context):
    """
    Validasi konsisten aturan waktu:
    - Scan menit ke-20 (dengan token hasil rotasi aktif) -> status 'terlambat'
    - Scan menit ke-35 (> 30 menit) -> ditolak (OUTSIDE_TIME_WINDOW)
    """
    _client, session_factory = test_context
    sch_if301 = _get_schedule_by_course_code(session_factory, "IF301")

    qr_service = QRCodeService()
    att_service = AttendanceService(qr_service=qr_service)

    base_now = datetime.now(timezone.utc)
    start_time = base_now - timedelta(minutes=20)

    with session_factory() as db:
        # Sesi dibuka 20 menit lalu (token awal sudah expired 5 menit lalu)
        initial = qr_service.create_or_rotate_session_qr(
            db, sch_if301.id, valid_minutes=15, now_utc=start_time
        )
        old_expired_token = initial.token

        # Token awal di menit ke-20 harus ditolak karena expired
        with pytest.raises(Exception) as exc_exp:
            att_service.record_scan(db, token=old_expired_token, nim="2024001", now_utc=base_now)
        assert getattr(exc_exp.value, "error_code", "") == "TOKEN_EXPIRED"

        # Dosen rotasi QR pada menit ke-18 (valid 15 menit -> sampai menit ke-33)
        rotated = qr_service.create_or_rotate_session_qr(
            db,
            sch_if301.id,
            valid_minutes=15,
            rotate_existing=True,
            now_utc=start_time + timedelta(minutes=18),
        )

        # Mahasiswa scan di menit ke-20 -> harus tercatat TERLAMBAT
        late_res = att_service.record_scan(
            db, token=rotated.token, nim="2024001", now_utc=base_now
        )
        assert late_res["success"] is True
        assert late_res["status"] == "terlambat"

        # Mahasiswa lain scan di menit ke-32 (> 30 menit meski token belum expired) -> harus DITOLAK
        with pytest.raises(Exception) as exc_out:
            att_service.record_scan(
                db,
                token=rotated.token,
                nim="2024002",
                now_utc=start_time + timedelta(minutes=32),
            )
        assert getattr(exc_out.value, "error_code", "") == "OUTSIDE_TIME_WINDOW"


def test_optional_geolocation_validation(test_context):
    """Geolokasi opsional memvalidasi radius saat dikirim, dan menolak jika di luar radius."""
    client, session_factory = test_context
    sch_if301 = _get_schedule_by_course_code(session_factory, "IF301")

    r_qr = client.get(f"/attendance/qr/{sch_if301.id}")
    token = r_qr.headers["x-attendance-token"]

    # Di luar radius kampus (> 5 km) -> ditolak
    far_res = client.post(
        "/attendance/scan",
        json={"token": token, "nim": "2024002", "latitude": -6.25, "longitude": 106.85},
    )
    assert far_res.status_code == 403
    assert far_res.json()["error_code"] == "GEOLOCATION_OUT_OF_RANGE"

    # Di dalam radius ruang kuliah -> berhasil & verified
    near_res = client.post(
        "/attendance/scan",
        json={
            "token": token,
            "nim": "2024002",
            "latitude": sch_if301.latitude,
            "longitude": sch_if301.longitude,
        },
    )
    assert near_res.status_code == 200
    assert near_res.json()["data"]["geolocation_status"] == "verified"
    assert near_res.json()["data"]["distance_meters"] == 0.0


def test_rate_limiting_blocks_spam_scans(test_context):
    """Rate limiting memblokir permintaan berlebih pada POST /attendance/scan dengan HTTP 429."""
    client, session_factory = test_context
    sch_if301 = _get_schedule_by_course_code(session_factory, "IF301")
    r_qr = client.get(f"/attendance/qr/{sch_if301.id}")
    token = r_qr.headers["x-attendance-token"]

    scan_rate_limiter.configure(max_requests=3, window_seconds=60)
    scan_rate_limiter.reset()

    for idx in range(3):
        client.post("/attendance/scan", json={"token": token, "nim": f"202400{idx + 1}"})

    blocked = client.post("/attendance/scan", json={"token": token, "nim": "2024004"})
    assert blocked.status_code == 429
    assert blocked.json()["error_code"] == "RATE_LIMIT_EXCEEDED"
    assert "retry-after" in blocked.headers


def test_attendance_reports_warning_and_excel_export(test_context):
    """Laporan per mahasiswa & per MK akurat, memberi warning <75%, dan export Excel valid."""
    client, _session_factory = test_context

    # Laporan per mahasiswa
    stu_rep = client.get("/api/reports/students")
    assert stu_rep.status_code == 200
    stu_data = stu_rep.json()
    assert stu_data["total_rows"] > 0
    assert stu_data["warning_count"] > 0

    # Verifikasi konsistensi perhitungan setiap baris
    for row in stu_data["records"]:
        assert row["hadir_count"] + row["terlambat_count"] + row["tidak_hadir_count"] == row["total_meetings"]
        expected_pct = round(((row["hadir_count"] + row["terlambat_count"]) / row["total_meetings"]) * 100.0, 2)
        assert row["attendance_percentage"] == expected_pct
        assert row["is_warning"] == (expected_pct < 75.0)

    # Laporan per mata kuliah
    crs_rep = client.get("/api/reports/courses")
    assert crs_rep.status_code == 200
    courses = crs_rep.json()["courses"]
    if303 = next(c for c in courses if c["course_code"] == "IF303")
    assert if303["below_threshold_count"] >= 4
    assert all(s["attendance_percentage"] < 75.0 for s in if303["below_threshold_students"])

    # Export Excel (.xlsx) untuk IF303 dan validasi isi dengan openpyxl
    xlsx_res = client.get(f"/api/reports/export/excel?course_id={if303['course_id']}")
    assert xlsx_res.status_code == 200
    assert "spreadsheetml" in xlsx_res.headers["content-type"]
    wb = load_workbook(io.BytesIO(xlsx_res.content))
    assert "Laporan Kehadiran" in wb.sheetnames
    assert "Ringkasan Mata Kuliah" in wb.sheetnames
    assert "Detail Log Presensi" in wb.sheetnames

    ws = wb["Laporan Kehadiran"]
    assert ws["B4"].value == "NIM"
    assert ws["J4"].value == "Persentase (%)"
    # Jumlah baris data mahasiswa di Excel sama persis dengan laporan aplikasi
    excel_nims = [ws.cell(row=r, column=2).value for r in range(5, 5 + len(if303["students"]))]
    api_nims = [s["nim"] for s in if303["students"]]
    assert excel_nims == api_nims


def test_ai_attendance_insights_and_insufficient_data_handling(test_context):
    """AI Attendance Analyzer menghasilkan structured JSON, early warning, pola Senin/07:00, dan fallback data minim."""
    client, _session_factory = test_context

    # 1. Live database actual data analysis
    res = client.get("/api/insights")
    assert res.status_code == 200
    body = res.json()
    for required_key in ("insights", "warnings", "risk_students", "attendance_patterns", "actions"):
        assert required_key in body
        assert isinstance(body[required_key], list)

    assert body["sufficient_data"] is True
    assert len(body["risk_students"]) >= 5
    assert len(body["warnings"]) > 0
    assert len(body["actions"]) > 0
    assert any("Senin" in p["description"] for p in body["attendance_patterns"])
    assert any("07:00" in p["description"] for p in body["attendance_patterns"])

    # 2. Custom JSON array POST /api/insights/analyze (data tidak cukup)
    insufficient = client.post(
        "/api/insights/analyze",
        json={
            "attendance_records": [
                {"nim": "2024001", "student_name": "Ahmad", "course_code": "IF301", "status": "hadir"}
            ]
        },
    )
    assert insufficient.status_code == 200
    ins_body = insufficient.json()
    assert ins_body["sufficient_data"] is False
    assert ins_body["risk_students"] == []
    assert "belum" in ins_body["message"].lower()


def test_ui_dashboard_and_history_endpoints(test_context):
    """Halaman UI utama, dashboard, jadwal, dan riwayat mahasiswa berjalan tanpa error."""
    client, _session_factory = test_context

    assert client.get("/").status_code == 200
    assert client.get("/health").status_code == 200
    assert client.get("/api/dashboard").status_code == 200
    assert client.get("/api/schedules").status_code == 200
    hist = client.get("/api/students/2024003/history")
    assert hist.status_code == 200
    assert hist.json()["student"]["nim"] == "2024003"
    assert hist.json()["total_records"] > 0
