from __future__ import annotations

from collections import defaultdict
from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.exceptions import NotFoundError
from app.models.entities import (
    Billing,
    BillingStatus,
    Payment,
    PaymentStatus,
    ReminderLog,
    Student,
)
from app.services.krs_service import KRSService
from app.services.receipt_service import ReceiptService


class DashboardService:
    """Service analitik & agregasi real-time untuk Dashboard Keuangan Admin dan Mahasiswa."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_overview(self) -> dict[str, Any]:
        billings = self.db.execute(select(Billing)).scalars().all()
        students = self.db.execute(select(Student)).scalars().all()

        total_billed = sum(int(b.total) for b in billings)
        total_paid = sum(int(b.amount_paid) for b in billings)
        total_remaining = sum(int(b.remaining_amount) for b in billings)
        total_penalty = sum(int(b.penalty_amount) for b in billings)

        collection_rate = (
            round((total_paid / total_billed) * 100.0, 2) if total_billed > 0 else 0.0
        )

        status_counts = {
            BillingStatus.UNPAID.value: 0,
            BillingStatus.PARTIAL.value: 0,
            BillingStatus.PAID.value: 0,
            BillingStatus.OVERDUE.value: 0,
        }
        for b in billings:
            status_counts[b.status] = status_counts.get(b.status, 0) + 1

        blocked_students = set()
        for b in billings:
            if b.status != BillingStatus.PAID.value or b.remaining_amount > 0:
                blocked_students.add(b.nim)

        today = date.today()
        overdue_2_months = [
            b for b in billings if b.days_overdue(today) > 60 and b.remaining_amount > 0
        ]

        return {
            "total_students": len(students),
            "active_students": sum(1 for s in students if s.is_active),
            "total_billings": len(billings),
            "total_billed": total_billed,
            "total_paid": total_paid,
            "total_remaining": total_remaining,
            "total_penalty": total_penalty,
            "collection_rate": collection_rate,
            "status_counts": status_counts,
            "krs_blocked_students_count": len(blocked_students),
            "krs_eligible_students_count": max(0, len(students) - len(blocked_students)),
            "overdue_more_than_2_months_count": len({b.nim for b in overdue_2_months}),
        }

    def get_per_student_summary(
        self, *, search: str | None = None, arrears_only: bool = False
    ) -> list[dict[str, Any]]:
        students = (
            self.db.execute(
                select(Student)
                .options(joinedload(Student.billings))
                .order_by(Student.nim.asc())
            )
            .unique()
            .scalars()
            .all()
        )

        rows: list[dict[str, Any]] = []
        today = date.today()
        for student in students:
            if search:
                q = search.strip().lower()
                if q not in student.nim.lower() and q not in student.nama.lower():
                    continue

            total_billed = sum(int(b.total) for b in student.billings)
            total_paid = sum(int(b.amount_paid) for b in student.billings)
            total_remaining = sum(int(b.remaining_amount) for b in student.billings)
            paid_count = sum(
                1 for b in student.billings if b.status == BillingStatus.PAID.value
            )
            unpaid_count = sum(
                1 for b in student.billings if b.status != BillingStatus.PAID.value
            )
            overdue_count = sum(
                1
                for b in student.billings
                if b.status == BillingStatus.OVERDUE.value or b.is_overdue(today)
            )
            max_days_overdue = max(
                (b.days_overdue(today) for b in student.billings), default=0
            )

            if arrears_only and total_remaining <= 0:
                continue

            if total_remaining <= 0 and len(student.billings) > 0:
                arrears_status = "lunas"
            elif overdue_count > 0:
                arrears_status = "menunggak_overdue"
            elif total_remaining > 0:
                arrears_status = "belum_lunas"
            else:
                arrears_status = "belum_ada_tagihan"

            rows.append(
                {
                    "nim": student.nim,
                    "student_name": student.nama,
                    "email": student.email,
                    "program_studi": student.program_studi,
                    "angkatan": student.angkatan,
                    "is_active": student.is_active,
                    "total_billings_count": len(student.billings),
                    "total_billed": total_billed,
                    "total_paid": total_paid,
                    "total_remaining": total_remaining,
                    "paid_count": paid_count,
                    "unpaid_count": unpaid_count,
                    "overdue_count": overdue_count,
                    "max_days_overdue": max_days_overdue,
                    "arrears_status": arrears_status,
                    "krs_eligible": total_remaining <= 0,
                }
            )

        rows.sort(key=lambda r: (-r["total_remaining"], r["nim"]))
        return rows

    def get_per_prodi_summary(self) -> list[dict[str, Any]]:
        billings = self.db.execute(select(Billing)).scalars().all()
        grouped: dict[str, list[Billing]] = defaultdict(list)
        for b in billings:
            grouped[b.program_studi].append(b)

        results: list[dict[str, Any]] = []
        for prodi, items in sorted(grouped.items()):
            total_billed = sum(int(b.total) for b in items)
            total_paid = sum(int(b.amount_paid) for b in items)
            total_arrears = sum(int(b.remaining_amount) for b in items)
            collection_rate = (
                round((total_paid / total_billed) * 100.0, 2)
                if total_billed > 0
                else 0.0
            )
            results.append(
                {
                    "program_studi": prodi,
                    "billing_count": len(items),
                    "paid_count": sum(
                        1 for b in items if b.status == BillingStatus.PAID.value
                    ),
                    "overdue_count": sum(
                        1 for b in items if b.status == BillingStatus.OVERDUE.value
                    ),
                    "total_billed": total_billed,
                    "total_paid": total_paid,
                    "total_arrears": total_arrears,
                    "collection_rate": collection_rate,
                }
            )
        return results

    def get_monthly_payments(self) -> dict[str, Any]:
        payments = (
            self.db.execute(
                select(Payment)
                .where(Payment.status == PaymentStatus.SUCCESS.value)
                .order_by(Payment.payment_date.asc())
            )
            .scalars()
            .all()
        )

        monthly_totals: dict[str, dict[str, int]] = defaultdict(
            lambda: {"total_amount": 0, "transaction_count": 0}
        )
        for p in payments:
            month_key = p.payment_date.strftime("%Y-%m")
            monthly_totals[month_key]["total_amount"] += int(p.amount)
            monthly_totals[month_key]["transaction_count"] += 1

        month_names = {
            "01": "Jan",
            "02": "Feb",
            "03": "Mar",
            "04": "Apr",
            "05": "Mei",
            "06": "Jun",
            "07": "Jul",
            "08": "Agu",
            "09": "Sep",
            "10": "Okt",
            "11": "Nov",
            "12": "Des",
        }

        series: list[dict[str, Any]] = []
        prev_amount: int | None = None
        for key in sorted(monthly_totals.keys()):
            year, month = key.split("-")
            amt = monthly_totals[key]["total_amount"]
            cnt = monthly_totals[key]["transaction_count"]
            mom_change_pct: float | None = None
            if prev_amount is not None and prev_amount > 0:
                mom_change_pct = round(((amt - prev_amount) / prev_amount) * 100.0, 2)
            series.append(
                {
                    "month": key,
                    "label": f"{month_names.get(month, month)} {year}",
                    "total_amount": amt,
                    "transaction_count": cnt,
                    "mom_change_percent": mom_change_pct,
                }
            )
            prev_amount = amt

        trend_direction = "stabil"
        if len(series) >= 2:
            if series[-1]["total_amount"] > series[-2]["total_amount"]:
                trend_direction = "naik"
            elif series[-1]["total_amount"] < series[-2]["total_amount"]:
                trend_direction = "turun"

        return {
            "months": series,
            "total_all_months": sum(item["total_amount"] for item in series),
            "average_monthly": (
                int(round(sum(item["total_amount"] for item in series) / len(series)))
                if series
                else 0
            ),
            "trend_direction": trend_direction,
        }

    def get_student_dashboard(self, nim: str) -> dict[str, Any]:
        student = (
            self.db.execute(
                select(Student)
                .options(joinedload(Student.billings).joinedload(Billing.payments))
                .where(Student.nim == nim.strip())
            )
            .unique()
            .scalar_one_or_none()
        )
        if student is None:
            raise NotFoundError(f"Mahasiswa dengan NIM '{nim}' tidak ditemukan.")

        billings_sorted = sorted(
            student.billings, key=lambda b: (b.due_date, b.id), reverse=True
        )
        payments = (
            self.db.execute(
                select(Payment)
                .options(joinedload(Payment.billing).joinedload(Billing.student))
                .join(Billing, Payment.billing_id == Billing.id)
                .where(Billing.nim == student.nim)
                .order_by(Payment.payment_date.desc())
            )
            .unique()
            .scalars()
            .all()
        )
        reminders = (
            self.db.execute(
                select(ReminderLog)
                .options(joinedload(ReminderLog.billing).joinedload(Billing.student))
                .where(ReminderLog.nim == student.nim)
                .order_by(ReminderLog.sent_at.desc())
            )
            .unique()
            .scalars()
            .all()
        )

        krs_info = KRSService(self.db).check_krs_eligibility(student.nim)
        receipts = ReceiptService(self.db).list_receipts(nim=student.nim)

        total_billed = sum(int(b.total) for b in billings_sorted)
        total_paid = sum(int(b.amount_paid) for b in billings_sorted)
        total_remaining = sum(int(b.remaining_amount) for b in billings_sorted)

        return {
            "student": student.to_dict(),
            "summary": {
                "total_billed": total_billed,
                "total_paid": total_paid,
                "total_remaining": total_remaining,
                "paid_count": sum(
                    1 for b in billings_sorted if b.status == BillingStatus.PAID.value
                ),
                "unpaid_count": sum(
                    1 for b in billings_sorted if b.status != BillingStatus.PAID.value
                ),
                "overdue_count": sum(
                    1
                    for b in billings_sorted
                    if b.status == BillingStatus.OVERDUE.value
                ),
            },
            "krs_eligibility": krs_info,
            "billings": [b.to_dict(include_student=True) for b in billings_sorted],
            "payments": [p.to_dict() for p in payments],
            "reminders": [r.to_dict() for r in reminders],
            "receipts": receipts,
        }
