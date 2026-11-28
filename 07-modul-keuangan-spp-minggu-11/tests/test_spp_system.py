from __future__ import annotations

from datetime import date, timedelta
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app
from app.models.entities import Billing, BillingStatus, Payment, ReminderLog, Student
from app.security import compute_webhook_signature
from app.seed import seed_demo_data
from app.services.billing_service import BillingService
from app.services.financial_report_service import FinancialReportService
from app.services.krs_service import KRSService
from app.services.payment_service import PaymentService
from app.services.reminder_service import ReminderService


@pytest.fixture()
def test_db(tmp_path):
    db_file = tmp_path / "test_spp.db"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _set_fk(dbapi_conn, _rec):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON;")
        cursor.execute("PRAGMA journal_mode=WAL;")
        cursor.execute("PRAGMA busy_timeout=5000;")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = TestingSession()
    seed_demo_data(db)
    try:
        yield db, TestingSession
    finally:
        db.close()
        engine.dispose()


@pytest.fixture()
def client(test_db):
    _db, TestingSession = test_db

    def _override_get_db():
        session = TestingSession()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()


def _login(client: TestClient, username: str, password: str) -> None:
    resp = client.post(
        "/api/auth/login",
        json={"username": username, "password": password},
    )
    assert resp.status_code == 200, resp.text


# =============================================================================
# 1. BILLING GENERATION & PENALTY TESTS
# =============================================================================
def test_generate_billing_active_only_nominal_prodi_due_date_and_no_duplicates(test_db):
    db, _ = test_db
    svc = BillingService(db)

    start = date(2027, 2, 1)
    res = svc.generate_billing("2026-2", start_date=start, due_days=14)

    # 13 mahasiswa aktif (1 mahasiswa 2301007 berstatus cuti/non-aktif tidak ditagih)
    assert res["active_students_count"] == 13
    assert res["created_count"] == 13
    assert res["skipped_count"] == 0
    assert res["due_date"] == (start + timedelta(days=14)).isoformat()

    created = {b["nim"]: b for b in res["created_billings"]}
    assert "2301007" not in created
    assert created["2301001"]["total"] == 5_000_000  # Teknik
    assert created["2302001"]["total"] == 4_000_000  # Ekonomi
    assert created["2301001"]["status"] == BillingStatus.UNPAID.value

    # Panggil ulang untuk semester yang sama -> tidak boleh ada duplikat
    res_dup = svc.generate_billing("2026-2", start_date=start, due_days=14)
    assert res_dup["created_count"] == 0
    assert res_dup["skipped_count"] == 13


def test_late_payment_penalty_and_configurable_policy(test_db):
    db, _ = test_db
    svc = BillingService(db)

    # Ambil tagihan 2026-1 milik 2301006 (Teknik, Rp5.000.000, status unpaid)
    billing = db.execute(
        select(Billing).where(Billing.nim == "2301006", Billing.semester == "2026-1")
    ).scalar_one()
    assert billing.status == BillingStatus.UNPAID.value
    assert billing.penalty_amount == 0

    # Simulasi tanggal 45 hari setelah jatuh tempo -> 2 periode 30 hari = 4% dari 5jt = Rp200.000
    future_date = billing.due_date + timedelta(days=45)
    result = svc.apply_late_penalties(as_of=future_date)
    assert result["updated_count"] >= 1

    db.refresh(billing)
    assert billing.status == BillingStatus.OVERDUE.value
    assert billing.penalty_amount == 200_000
    assert billing.total == 5_200_000

    # Ubah kebijakan menjadi fixed_per_month Rp150.000/30 hari
    svc.update_penalty_policy(
        mode="fixed_per_month",
        rate_percent=2.0,
        fixed_amount=150_000,
        max_percent=10.0,
    )
    svc.apply_late_penalties(as_of=future_date)
    db.refresh(billing)
    assert billing.penalty_amount == 300_000
    assert billing.total == 5_300_000


# =============================================================================
# 2. PAYMENT PROCESSING & ATOMIC TRANSACTION TESTS
# =============================================================================
def test_manual_payment_partial_to_paid_and_receipt(test_db):
    db, _ = test_db
    svc = PaymentService(db)

    billing = db.execute(
        select(Billing).where(Billing.nim == "2301006", Billing.semester == "2026-1")
    ).scalar_one()
    assert billing.status == BillingStatus.UNPAID.value

    # Pembayaran parsial Rp2.000.000 -> status menjadi partial
    res1 = svc.process_payment(billing.id, 2_000_000, "VA_BCA", as_of=billing.due_date)
    assert res1["billing"]["status"] == BillingStatus.PARTIAL.value
    assert res1["billing"]["amount_paid"] == 2_000_000
    assert res1["billing"]["remaining_amount"] == 3_000_000
    assert res1["receipt"]["receipt_number"].startswith("RCP-")

    # Pelunasan sisa Rp3.000.000 -> status menjadi paid
    res2 = svc.process_payment(billing.id, 3_000_000, "QRIS", as_of=billing.due_date)
    assert res2["billing"]["status"] == BillingStatus.PAID.value
    assert res2["billing"]["remaining_amount"] == 0

    # Validasi nominal <= 0 ditolak
    with pytest.raises(Exception):
        svc.process_payment(billing.id, 0, "VA_BCA")


def test_payment_processing_atomic_rollback_on_failure(test_db):
    db, _ = test_db
    svc = PaymentService(db)

    billing = db.execute(
        select(Billing).where(Billing.nim == "2302006", Billing.semester == "2026-1")
    ).scalar_one()
    initial_paid = billing.amount_paid
    initial_count = len(db.execute(select(Payment).where(Payment.billing_id == billing.id)).scalars().all())

    # Paksa kegagalan saat pembuatan receipt setelah Payment & Billing sempat diubah
    with patch.object(
        svc.receipt_service,
        "create_and_send_receipt",
        side_effect=RuntimeError("Simulasi kegagalan DB tengah transaksi"),
    ):
        with pytest.raises(RuntimeError):
            svc.process_payment(billing.id, 4_000_000, "VA_BCA", transaction_id="TRX-ROLLBACK-TEST")

    db.refresh(billing)
    after_count = len(db.execute(select(Payment).where(Payment.billing_id == billing.id)).scalars().all())
    assert billing.amount_paid == initial_paid
    assert billing.status == BillingStatus.UNPAID.value
    assert after_count == initial_count


# =============================================================================
# 3. KRS BLOCKING TESTS
# =============================================================================
def test_krs_eligibility_blocked_for_arrears_and_allowed_when_paid(test_db):
    db, _ = test_db
    krs_svc = KRSService(db)
    pay_svc = PaymentService(db)

    # Mahasiswa lunas (2301001) -> eligible
    ok_res = krs_svc.check_krs_eligibility("2301001")
    assert ok_res["eligible"] is True

    # Mahasiswa dengan tunggakan (2301006 punya 1 tagihan unpaid 2026-1) -> terblokir
    blocked_res = krs_svc.check_krs_eligibility("2301006")
    assert blocked_res["eligible"] is False
    assert blocked_res["message"] == "Mahasiswa memiliki tunggakan SPP"

    # Lunasi tagihan 2301006 -> langsung menjadi eligible!
    billing = db.execute(
        select(Billing).where(Billing.nim == "2301006", Billing.semester == "2026-1")
    ).scalar_one()
    pay_svc.process_payment(billing.id, billing.remaining_amount, "VA_BCA")

    unblocked_res = krs_svc.check_krs_eligibility("2301006")
    assert unblocked_res["eligible"] is True
    assert unblocked_res["total_arrears"] == 0


# =============================================================================
# 4. AUTOMATIC REMINDER TESTS (NO DUPLICATE)
# =============================================================================
def test_automatic_reminder_categories_and_deduplication(test_db):
    db, _ = test_db
    svc = ReminderService(db)

    # Seed sudah menjalankan reminder hari ini; cek bahwa ketiga kategori tercatat
    all_logs = db.execute(select(ReminderLog)).scalars().all()
    types_sent = {r.reminder_type for r in all_logs}
    assert ReminderService.TYPE_BEFORE_DUE in types_sent
    assert ReminderService.TYPE_OVERDUE in types_sent
    assert ReminderService.TYPE_OVERDUE_2_MONTHS in types_sent

    # Pastikan konten pesan mengandung nama, nomor tagihan, total, sisa, jatuh tempo
    sample = all_logs[0]
    assert "Nama Mahasiswa" in sample.message
    assert "Nomor Tagihan" in sample.message
    assert "Total Tagihan" in sample.message
    assert "Sisa Tagihan" in sample.message
    assert "Tanggal Jatuh Tempo" in sample.message

    # Jalankan ulang pada tanggal sama -> tidak boleh mengirim duplikat
    second_run = svc.run_scheduled_reminders(as_of=date.today())
    assert second_run["sent_count"] == 0
    assert second_run["skipped_duplicate_count"] > 0


# =============================================================================
# 5. PAYMENT WEBHOOK API, SIGNATURE, & IDEMPOTENCY TESTS
# =============================================================================
def test_webhook_signature_verification_processing_and_idempotency(client, test_db):
    db, _ = test_db
    billing = db.execute(
        select(Billing).where(Billing.nim == "2301006", Billing.semester == "2026-1")
    ).scalar_one()
    billing_id = billing.id
    amount = billing.remaining_amount
    db.commit()  # Lepaskan read transaction agar SQLite tidak terkunci saat TestClient menulis

    tx_id = "TRX-WEBHOOK-001"

    # 1. Signature tidak valid -> ditolak HTTP 401
    bad_resp = client.post(
        "/payment/webhook",
        json={
            "transaction_id": tx_id,
            "billing_id": billing_id,
            "amount": amount,
            "status": "success",
            "signature": "invalid-signature-xyz",
        },
    )
    assert bad_resp.status_code == 401

    # 2. Signature valid -> HTTP 200 OK & tagihan berubah menjadi PAID
    valid_sig = compute_webhook_signature(tx_id, billing_id, amount, "success")
    payload = {
        "transaction_id": tx_id,
        "billing_id": billing_id,
        "amount": amount,
        "status": "success",
        "signature": valid_sig,
    }
    ok_resp = client.post("/payment/webhook", json=payload)
    assert ok_resp.status_code == 200, ok_resp.text
    body = ok_resp.json()
    assert body["ok"] is True
    assert body["idempotent"] is False
    assert body["billing"]["status"] == "paid"
    assert body["receipt"]["receipt_number"].startswith("RCP-")

    # 3. Kirim ulang payload yang sama persis -> HTTP 200 OK idempotent, TIDAK mencatat pembayaran ganda!
    dup_resp = client.post("/payment/webhook", json=payload)
    assert dup_resp.status_code == 200
    dup_body = dup_resp.json()
    assert dup_body["ok"] is True
    assert dup_body["idempotent"] is True

    db.expire_all()
    payments_for_tx = db.execute(
        select(Payment).where(Payment.transaction_id == tx_id)
    ).scalars().all()
    assert len(payments_for_tx) == 1
    refreshed = db.get(Billing, billing_id)
    assert refreshed.amount_paid == amount


# =============================================================================
# 6. DASHBOARD, KRS SUBMIT API, & AI FINANCIAL REPORT TESTS
# =============================================================================
def test_dashboard_krs_api_and_ai_financial_report(client):
    _login(client, "admin", "admin123")

    # Dashboard overview & collection rate accuracy
    ov = client.get("/api/dashboard/overview").json()
    expected_rate = round((ov["total_paid"] / ov["total_billed"]) * 100.0, 2)
    assert ov["collection_rate"] == expected_rate
    assert ov["total_students"] == 14

    # Dashboard per prodi (Teknik & Ekonomi)
    prodi = client.get("/api/dashboard/prodi").json()["items"]
    prodi_names = {p["program_studi"] for p in prodi}
    assert {"Teknik", "Ekonomi"}.issubset(prodi_names)

    # Monthly payments chart data
    monthly = client.get("/api/dashboard/monthly-payments").json()
    assert len(monthly["months"]) >= 3

    # KRS submit API: mahasiswa menunggak ditolak 403, mahasiswa lunas berhasil 200
    krs_blocked = client.post(
        "/api/krs/submit",
        json={
            "nim": "2301002",
            "semester": "2026-1",
            "courses": [{"code": "IF301", "name": "PBO", "sks": 3}],
        },
    )
    assert krs_blocked.status_code == 403
    assert "tunggakan" in krs_blocked.json()["message"].lower()

    krs_ok = client.post(
        "/api/krs/submit",
        json={
            "nim": "2301001",
            "semester": "2026-1",
            "courses": [{"code": "IF301", "name": "PBO", "sks": 3}],
        },
    )
    assert krs_ok.status_code == 200
    assert krs_ok.json()["ok"] is True

    # AI Financial Report dari database
    report = client.get("/api/ai-report").json()
    assert report["is_empty"] is False
    assert report["overdue_more_than_2_months_count"] >= 3
    assert len(report["top_debtors"]) > 0
    assert any("2 bulan" in rec.lower() for rec in report["recommendations"])

    # AI Financial Report dari CSV upload / text
    csv_sample = (
        "nim,jumlah,tanggal,status\n"
        "2301001,5000000,2026-11-10,paid\n"
        "2301002,5000000,2026-07-01,overdue\n"
    )
    csv_report = client.post(
        "/api/ai-report/csv",
        json={"csv_content": csv_sample, "reference_month": "2026-11"},
    ).json()
    assert csv_report["total_revenue"] == 5_000_000
    assert csv_report["collection_rate"] == 50.0
    assert csv_report["overdue_more_than_2_months_count"] == 1

    # AI Financial Report dengan CSV kosong
    empty_report = client.post(
        "/api/ai-report/csv",
        json={"csv_content": "   "},
    ).json()
    assert empty_report["is_empty"] is True
    assert empty_report["total_revenue"] == 0


# =============================================================================
# 7. APSCHEDULER & STUDENT PORTAL ACCESS TESTS
# =============================================================================
def test_scheduler_jobs_active_and_student_portal_access(client):
    _login(client, "admin", "admin123")
    jobs_resp = client.get("/api/scheduler/jobs")
    assert jobs_resp.status_code == 200
    job_ids = {j["id"] for j in jobs_resp.json()["jobs"]}
    assert {"semester_billing_job", "daily_penalty_job", "daily_reminder_job"}.issubset(job_ids)

    # Login sebagai mahasiswa menunggak (2301002) -> bisa akses dashboard sendiri, tidak bisa akses NIM lain
    _login(client, "2301002", "mhs123")
    own = client.get("/api/dashboard/student/2301002")
    assert own.status_code == 200
    own_data = own.json()
    assert own_data["student"]["nim"] == "2301002"
    assert own_data["krs_eligibility"]["eligible"] is False
    assert len(own_data["reminders"]) >= 1

    forbidden = client.get("/api/dashboard/student/2301001")
    assert forbidden.status_code == 403

