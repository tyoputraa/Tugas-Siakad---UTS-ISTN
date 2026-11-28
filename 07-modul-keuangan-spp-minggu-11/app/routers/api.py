from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, File, Form, Header, Query, UploadFile
from fastapi.responses import PlainTextResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_admin, require_user
from app.exceptions import ForbiddenError, ValidationError
from app.models.entities import Student
from app.schemas import (
    CsvReportRequest,
    GenerateBillingRequest,
    KRSSubmitRequest,
    ManualPaymentRequest,
    PenaltyConfigRequest,
    SemesterConfigRequest,
    SimulateGatewayRequest,
    WebhookPayload,
)
from app.services.billing_service import BillingService
from app.services.dashboard_service import DashboardService
from app.services.financial_report_service import FinancialReportService
from app.services.krs_service import KRSService
from app.services.payment_service import PaymentService
from app.services.receipt_service import ReceiptService
from app.services.reminder_service import ReminderService
from app.services.scheduler_service import scheduler_service
from app.services.webhook_service import PaymentWebhookService

router = APIRouter(tags=["Modul Keuangan SPP"])


# =============================================================================
# 1. PAYMENT WEBHOOK ENDPOINT (Sesuai spesifikasi: POST /payment/webhook)
# =============================================================================
@router.post("/payment/webhook")
def payment_webhook(
    payload: WebhookPayload,
    x_webhook_signature: str | None = Header(default=None, alias="X-Webhook-Signature"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Endpoint penerima notifikasi dari payment gateway (dapat diuji via curl)."""
    return PaymentWebhookService(db).handle_webhook(
        payload.model_dump(),
        header_signature=x_webhook_signature,
    )


@router.post("/api/webhook/simulate")
def simulate_gateway_payment(
    payload: SimulateGatewayRequest,
    user: dict[str, Any] = Depends(require_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    # Mahasiswa hanya boleh mensimulasikan pembayaran tagihannya sendiri
    if user["role"] == "mahasiswa":
        detail = BillingService(db).get_billing_detail(payload.billing_id)
        if detail["nim"] != user.get("student_nim"):
            raise ForbiddenError("Anda hanya dapat membayar tagihan milik Anda sendiri.")
    return PaymentWebhookService(db).simulate_gateway_payment(
        billing_id=payload.billing_id,
        amount=payload.amount,
        payment_method=payload.payment_method,
        status=payload.status,
        transaction_id=payload.transaction_id,
    )


@router.post("/api/webhook/sample-curl")
def build_sample_curl(
    payload: SimulateGatewayRequest,
    _user: dict[str, Any] = Depends(require_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return PaymentWebhookService(db).build_sample_webhook_payload(
        billing_id=payload.billing_id,
        amount=payload.amount,
        status=payload.status,
        payment_method=payload.payment_method,
        transaction_id=payload.transaction_id,
    )


@router.get("/api/webhook/logs")
def get_webhook_logs(
    limit: int = Query(default=50, ge=1, le=200),
    _admin: dict[str, Any] = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return {"items": PaymentWebhookService(db).list_webhook_logs(limit=limit)}


# =============================================================================
# 2. BILLING, SEMESTER & PENALTY ENDPOINTS
# =============================================================================
@router.get("/api/students")
def list_students(
    _user: dict[str, Any] = Depends(require_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    students = db.execute(select(Student).order_by(Student.nim.asc())).scalars().all()
    return {"items": [s.to_dict() for s in students]}


@router.get("/api/billings")
def list_billings(
    search: str | None = None,
    status: str | None = None,
    program_studi: str | None = None,
    semester: str | None = None,
    nim: str | None = None,
    user: dict[str, Any] = Depends(require_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    effective_nim = user.get("student_nim") if user["role"] == "mahasiswa" else nim
    items = BillingService(db).list_billings(
        search=search,
        status=status,
        program_studi=program_studi,
        semester=semester,
        nim=effective_nim,
    )
    return {"items": items, "total_count": len(items)}


@router.get("/api/billings/{billing_id}")
def get_billing_detail(
    billing_id: int,
    user: dict[str, Any] = Depends(require_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    detail = BillingService(db).get_billing_detail(billing_id)
    if user["role"] == "mahasiswa" and detail["nim"] != user.get("student_nim"):
        raise ForbiddenError("Anda tidak memiliki akses ke tagihan mahasiswa lain.")
    return detail


@router.post("/api/billings/generate")
def generate_billing(
    payload: GenerateBillingRequest,
    _admin: dict[str, Any] = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return BillingService(db).generate_billing(
        payload.semester,
        start_date=payload.start_date,
        due_days=payload.due_days,
        semester_name=payload.semester_name,
    )


@router.post("/api/billings/apply-penalties")
def apply_late_penalties(
    _admin: dict[str, Any] = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return BillingService(db).apply_late_penalties()


@router.get("/api/settings/penalty")
def get_penalty_settings(
    _user: dict[str, Any] = Depends(require_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return BillingService(db).get_penalty_policy().to_dict()


@router.put("/api/settings/penalty")
def update_penalty_settings(
    payload: PenaltyConfigRequest,
    _admin: dict[str, Any] = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    policy = BillingService(db).update_penalty_policy(
        mode=payload.penalty_mode,
        rate_percent=payload.penalty_rate_percent,
        fixed_amount=payload.penalty_fixed_amount,
        max_percent=payload.penalty_max_percent,
    )
    return {"ok": True, "policy": policy.to_dict()}


@router.get("/api/semesters")
def list_semesters(
    _user: dict[str, Any] = Depends(require_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return {"items": BillingService(db).list_semesters()}


@router.post("/api/semesters")
def upsert_semester(
    payload: SemesterConfigRequest,
    _admin: dict[str, Any] = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    cfg = BillingService(db).upsert_semester_config(
        code=payload.code,
        name=payload.name,
        start_date=payload.start_date,
        due_days=payload.due_days,
        is_current=payload.is_current,
    )
    return {"ok": True, "semester": cfg.to_dict()}


# =============================================================================
# 3. PAYMENT PROCESSING & RECEIPT ENDPOINTS
# =============================================================================
@router.get("/api/payment-methods")
def list_payment_methods(
    _user: dict[str, Any] = Depends(require_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return {"items": PaymentService(db).list_payment_methods(active_only=True)}


@router.post("/api/payments")
def record_manual_payment(
    payload: ManualPaymentRequest,
    _admin: dict[str, Any] = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return PaymentService(db).process_payment(
        billing_id=payload.billing_id,
        amount=payload.amount,
        method=payload.method,
        source="manual",
        notes=payload.notes,
    )


@router.get("/api/payments")
def list_payments(
    search: str | None = None,
    method: str | None = None,
    source: str | None = None,
    nim: str | None = None,
    user: dict[str, Any] = Depends(require_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    effective_nim = user.get("student_nim") if user["role"] == "mahasiswa" else nim
    items = PaymentService(db).list_payments(
        search=search,
        method=method,
        source=source,
        nim=effective_nim,
    )
    return {"items": items, "total_count": len(items)}


@router.get("/api/payments/{payment_id}/receipt")
def get_payment_receipt(
    payment_id: int,
    user: dict[str, Any] = Depends(require_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    receipt = ReceiptService(db).get_receipt_by_payment(payment_id)
    if user["role"] == "mahasiswa":
        billing = receipt.get("billing") or {}
        if billing.get("nim") != user.get("student_nim"):
            raise ForbiddenError("Anda tidak memiliki akses ke kuitansi mahasiswa lain.")
    return receipt


@router.get("/api/receipts")
def list_receipts(
    nim: str | None = None,
    user: dict[str, Any] = Depends(require_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    effective_nim = user.get("student_nim") if user["role"] == "mahasiswa" else nim
    return {"items": ReceiptService(db).list_receipts(nim=effective_nim)}


# =============================================================================
# 4. KRS BLOCKING ENDPOINTS (Dapat dipanggil langsung oleh modul akademik)
# =============================================================================
@router.get("/api/krs/eligibility/{nim}")
def check_krs_eligibility(
    nim: str,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Service publik internal untuk modul akademik mengecek kelayakan pengisian KRS."""
    return KRSService(db).check_krs_eligibility(nim)


@router.get("/api/krs/eligibility")
def list_all_krs_eligibility(
    user: dict[str, Any] = Depends(require_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    service = KRSService(db)
    if user["role"] == "mahasiswa" and user.get("student_nim"):
        return {"items": [service.check_krs_eligibility(user["student_nim"])]}
    return {"items": service.list_all_eligibility()}


@router.post("/api/krs/submit")
def submit_krs(
    payload: KRSSubmitRequest,
    user: dict[str, Any] = Depends(require_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if user["role"] == "mahasiswa" and payload.nim != user.get("student_nim"):
        raise ForbiddenError("Anda hanya dapat mengisi KRS untuk NIM Anda sendiri.")
    return KRSService(db).submit_krs(
        nim=payload.nim,
        semester=payload.semester,
        courses=payload.courses,
    )


@router.get("/api/krs/submissions")
def list_krs_submissions(
    nim: str | None = None,
    user: dict[str, Any] = Depends(require_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    effective_nim = user.get("student_nim") if user["role"] == "mahasiswa" else nim
    return {"items": KRSService(db).list_submissions(nim=effective_nim)}


# =============================================================================
# 5. AUTOMATIC REMINDER & APSCHEDULER ENDPOINTS
# =============================================================================
@router.get("/api/reminders")
def list_reminders(
    nim: str | None = None,
    reminder_type: str | None = None,
    user: dict[str, Any] = Depends(require_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    effective_nim = user.get("student_nim") if user["role"] == "mahasiswa" else nim
    items = ReminderService(db).list_reminders(
        nim=effective_nim,
        reminder_type=reminder_type,
    )
    return {"items": items, "total_count": len(items)}


@router.post("/api/reminders/run")
def run_reminders_now(
    _admin: dict[str, Any] = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return ReminderService(db).run_scheduled_reminders()


@router.get("/api/scheduler/jobs")
def get_scheduler_jobs(
    _user: dict[str, Any] = Depends(require_user),
) -> dict[str, Any]:
    return {"jobs": scheduler_service.list_jobs()}


@router.post("/api/scheduler/jobs/{job_id}/run")
def trigger_scheduler_job(
    job_id: str,
    _admin: dict[str, Any] = Depends(require_admin),
) -> dict[str, Any]:
    try:
        result = scheduler_service.trigger_job_now(job_id)
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc
    return {"ok": True, "job_id": job_id, "result": result}


# =============================================================================
# 6. DASHBOARD KEUANGAN ENDPOINTS
# =============================================================================
@router.get("/api/dashboard/overview")
def dashboard_overview(
    _admin: dict[str, Any] = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return DashboardService(db).get_overview()


@router.get("/api/dashboard/students")
def dashboard_per_student(
    search: str | None = None,
    arrears_only: bool = False,
    _admin: dict[str, Any] = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    items = DashboardService(db).get_per_student_summary(
        search=search, arrears_only=arrears_only
    )
    return {"items": items, "total_count": len(items)}


@router.get("/api/dashboard/prodi")
def dashboard_per_prodi(
    _admin: dict[str, Any] = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return {"items": DashboardService(db).get_per_prodi_summary()}


@router.get("/api/dashboard/monthly-payments")
def dashboard_monthly_payments(
    _admin: dict[str, Any] = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return DashboardService(db).get_monthly_payments()


@router.get("/api/dashboard/student/{nim}")
def student_dashboard(
    nim: str,
    user: dict[str, Any] = Depends(require_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if user["role"] == "mahasiswa" and nim != user.get("student_nim"):
        raise ForbiddenError("Anda hanya dapat melihat dashboard milik Anda sendiri.")
    return DashboardService(db).get_student_dashboard(nim)


# =============================================================================
# 7. AI FINANCIAL REPORT ENDPOINTS
# =============================================================================
@router.get("/api/ai-report")
def get_ai_report_from_db(
    reference_month: str | None = None,
    _admin: dict[str, Any] = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return FinancialReportService(db).generate_report_from_db(
        reference_month=reference_month
    )


@router.post("/api/ai-report/csv")
def get_ai_report_from_csv_text(
    payload: CsvReportRequest,
    _admin: dict[str, Any] = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return FinancialReportService(db).generate_report_from_csv(
        payload.csv_content,
        reference_month=payload.reference_month,
    )


@router.post("/api/ai-report/upload")
async def get_ai_report_from_csv_file(
    file: UploadFile = File(...),
    reference_month: str | None = Form(default=None),
    _admin: dict[str, Any] = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    raw_bytes = await file.read()
    try:
        csv_text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValidationError("File CSV harus menggunakan encoding UTF-8.") from exc
    return FinancialReportService(db).generate_report_from_csv(
        csv_text,
        reference_month=reference_month or None,
    )


@router.get("/api/ai-report/export-csv")
def export_payment_csv(
    _admin: dict[str, Any] = Depends(require_admin),
    db: Session = Depends(get_db),
) -> PlainTextResponse:
    csv_text = FinancialReportService(db).export_payment_data_csv()
    return PlainTextResponse(
        content=csv_text,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="payment_data_spp.csv"'},
    )
