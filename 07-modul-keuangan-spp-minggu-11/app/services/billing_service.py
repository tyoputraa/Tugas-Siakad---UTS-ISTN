from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.exceptions import NotFoundError, ValidationError
from app.models.entities import (
    Billing,
    BillingStatus,
    SemesterConfig,
    Student,
    SystemSetting,
)


@dataclass
class PenaltyPolicy:
    """Kebijakan perhitungan denda keterlambatan yang dapat dikonfigurasi."""

    mode: str  # percentage_per_month | fixed_per_month
    rate_percent: float
    fixed_amount: int
    max_percent: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "penalty_mode": self.mode,
            "penalty_rate_percent": self.rate_percent,
            "penalty_fixed_amount": self.fixed_amount,
            "penalty_max_percent": self.max_percent,
            "assumption_note": (
                f"Mode '{self.mode}': "
                + (
                    f"{self.rate_percent}% dari tagihan pokok per periode 30 hari keterlambatan "
                    f"(plafon maksimal {self.max_percent}% dari tagihan pokok)."
                    if self.mode == "percentage_per_month"
                    else f"Nominal tetap Rp{self.fixed_amount:,} per periode 30 hari keterlambatan "
                    f"(plafon maksimal {self.max_percent}% dari tagihan pokok)."
                )
            ),
        }


class BillingService:
    """Service utama untuk manajemen tagihan SPP dan perhitungan denda keterlambatan."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.settings = get_settings()

    def get_tuition_amount(self, program_studi: str) -> int:
        """Menentukan nominal SPP berdasarkan program studi (Teknik: 5jt, Ekonomi: 4jt)."""
        normalized = program_studi.strip().lower()
        if "teknik" in normalized:
            return self.settings.tuition_teknik
        if "ekonomi" in normalized:
            return self.settings.tuition_ekonomi
        # Fallback jika ada prodi lain yang ditambahkan di masa depan
        return self.settings.tuition_ekonomi

    def get_penalty_policy(self) -> PenaltyPolicy:
        """Membaca konfigurasi denda dari database (fallback ke environment settings)."""
        rows = {
            row.key: row.value
            for row in self.db.execute(select(SystemSetting)).scalars().all()
        }
        return PenaltyPolicy(
            mode=rows.get("penalty_mode", self.settings.penalty_mode),
            rate_percent=float(
                rows.get("penalty_rate_percent", self.settings.penalty_rate_percent)
            ),
            fixed_amount=int(
                rows.get("penalty_fixed_amount", self.settings.penalty_fixed_amount)
            ),
            max_percent=float(
                rows.get("penalty_max_percent", self.settings.penalty_max_percent)
            ),
        )

    def update_penalty_policy(
        self,
        *,
        mode: str,
        rate_percent: float,
        fixed_amount: int,
        max_percent: float,
    ) -> PenaltyPolicy:
        """Memperbarui kebijakan denda keterlambatan secara persisten di database."""
        if mode not in ("percentage_per_month", "fixed_per_month"):
            raise ValidationError(
                "Mode denda harus 'percentage_per_month' atau 'fixed_per_month'."
            )
        updates = {
            "penalty_mode": (mode, "Mode perhitungan denda keterlambatan SPP"),
            "penalty_rate_percent": (
                str(rate_percent),
                "Persentase denda per periode 30 hari keterlambatan",
            ),
            "penalty_fixed_amount": (
                str(fixed_amount),
                "Nominal tetap denda per periode 30 hari keterlambatan (IDR)",
            ),
            "penalty_max_percent": (
                str(max_percent),
                "Batas maksimum total denda (% dari tagihan pokok)",
            ),
        }
        for key, (val, desc) in updates.items():
            setting = self.db.get(SystemSetting, key)
            if setting is None:
                self.db.add(SystemSetting(key=key, value=val, description=desc))
            else:
                setting.value = val
                setting.description = desc
        self.db.commit()
        return self.get_penalty_policy()

    def list_semesters(self) -> list[dict[str, Any]]:
        semesters = (
            self.db.execute(
                select(SemesterConfig).order_by(SemesterConfig.start_date.desc())
            )
            .scalars()
            .all()
        )
        return [s.to_dict() for s in semesters]

    def upsert_semester_config(
        self,
        *,
        code: str,
        name: str,
        start_date: date,
        due_days: int = 14,
        is_current: bool = False,
    ) -> SemesterConfig:
        code_clean = code.strip()
        if not code_clean:
            raise ValidationError("Kode semester wajib diisi.")

        if is_current:
            existing_currents = (
                self.db.execute(
                    select(SemesterConfig).where(SemesterConfig.is_current.is_(True))
                )
                .scalars()
                .all()
            )
            for item in existing_currents:
                item.is_current = False

        cfg = self.db.execute(
            select(SemesterConfig).where(SemesterConfig.code == code_clean)
        ).scalar_one_or_none()
        if cfg is None:
            cfg = SemesterConfig(
                code=code_clean,
                name=name.strip(),
                start_date=start_date,
                due_days=due_days,
                is_current=is_current,
            )
            self.db.add(cfg)
        else:
            cfg.name = name.strip()
            cfg.start_date = start_date
            cfg.due_days = due_days
            cfg.is_current = is_current
        self.db.commit()
        self.db.refresh(cfg)
        return cfg

    def get_current_semester_code(self) -> str:
        current = self.db.execute(
            select(SemesterConfig).where(SemesterConfig.is_current.is_(True))
        ).scalar_one_or_none()
        return current.code if current else self.settings.default_semester

    def generate_billing(
        self,
        semester: str,
        *,
        start_date: date | None = None,
        due_days: int | None = None,
        semester_name: str | None = None,
    ) -> dict[str, Any]:
        """Membuat tagihan SPP semester bagi seluruh mahasiswa aktif tanpa duplikasi.

        Aturan sesuai spesifikasi:
        - Nominal berdasarkan program studi (Teknik: Rp5.000.000, Ekonomi: Rp4.000.000)
        - Due date: 2 minggu (14 hari) setelah tanggal mulai semester
        - Status awal: 'unpaid'
        - Anti-duplikat per (nim, semester)
        """
        semester_clean = semester.strip()
        if not semester_clean:
            raise ValidationError("Parameter semester tidak boleh kosong.")

        sem_cfg = self.db.execute(
            select(SemesterConfig).where(SemesterConfig.code == semester_clean)
        ).scalar_one_or_none()

        resolved_start: date
        resolved_due_days: int
        if start_date is not None:
            resolved_start = start_date
            resolved_due_days = due_days or self.settings.default_due_days
            if sem_cfg is None:
                sem_cfg = SemesterConfig(
                    code=semester_clean,
                    name=semester_name or f"Semester {semester_clean}",
                    start_date=resolved_start,
                    due_days=resolved_due_days,
                    is_current=False,
                )
                self.db.add(sem_cfg)
                self.db.flush()
        elif sem_cfg is not None:
            resolved_start = sem_cfg.start_date
            resolved_due_days = due_days or sem_cfg.due_days
        else:
            resolved_start = self.settings.parsed_default_semester_start
            resolved_due_days = due_days or self.settings.default_due_days
            sem_cfg = SemesterConfig(
                code=semester_clean,
                name=semester_name or f"Semester {semester_clean}",
                start_date=resolved_start,
                due_days=resolved_due_days,
                is_current=False,
            )
            self.db.add(sem_cfg)
            self.db.flush()

        due_date_value = resolved_start + timedelta(days=resolved_due_days)

        active_students = (
            self.db.execute(
                select(Student)
                .where(Student.is_active.is_(True))
                .order_by(Student.nim.asc())
            )
            .scalars()
            .all()
        )

        existing_nims = set(
            self.db.execute(
                select(Billing.nim).where(Billing.semester == semester_clean)
            )
            .scalars()
            .all()
        )

        created_billings: list[Billing] = []
        skipped_nims: list[str] = []

        sem_compact = semester_clean.replace("-", "").replace("/", "")
        for student in active_students:
            if student.nim in existing_nims:
                skipped_nims.append(student.nim)
                continue

            base_amount = self.get_tuition_amount(student.program_studi)
            invoice_number = f"INV-{sem_compact}-{student.nim}"
            billing = Billing(
                invoice_number=invoice_number,
                student_id=student.id,
                nim=student.nim,
                semester=semester_clean,
                program_studi=student.program_studi,
                base_amount=base_amount,
                penalty_amount=0,
                total=base_amount,
                amount_paid=0,
                remaining_amount=base_amount,
                due_date=due_date_value,
                status=BillingStatus.UNPAID.value,
            )
            self.db.add(billing)
            created_billings.append(billing)

        self.db.commit()
        for b in created_billings:
            self.db.refresh(b)

        return {
            "semester": semester_clean,
            "start_date": resolved_start.isoformat(),
            "due_date": due_date_value.isoformat(),
            "active_students_count": len(active_students),
            "created_count": len(created_billings),
            "skipped_count": len(skipped_nims),
            "skipped_nims": skipped_nims,
            "created_billings": [b.to_dict(include_student=True) for b in created_billings],
        }

    def calculate_penalty_for_billing(
        self,
        billing: Billing,
        *,
        policy: PenaltyPolicy | None = None,
        as_of: date | None = None,
    ) -> int:
        """Menghitung nominal denda keterlambatan untuk 1 billing berdasarkan kebijakan aktif."""
        ref = as_of or date.today()
        if billing.status == BillingStatus.PAID.value or billing.remaining_amount <= 0:
            return billing.penalty_amount

        days_late = (ref - billing.due_date).days
        if days_late <= 0:
            return 0

        active_policy = policy or self.get_penalty_policy()
        # Setiap 30 hari keterlambatan (atau sebagiannya) dihitung 1 periode bulan denda
        late_periods = math.ceil(days_late / 30)

        if active_policy.mode == "fixed_per_month":
            raw_penalty = late_periods * active_policy.fixed_amount
        else:
            raw_penalty = int(
                round(
                    billing.base_amount
                    * (active_policy.rate_percent / 100.0)
                    * late_periods
                )
            )

        max_penalty = int(round(billing.base_amount * (active_policy.max_percent / 100.0)))
        return min(raw_penalty, max_penalty)

    def apply_late_penalties(self, as_of: date | None = None) -> dict[str, Any]:
        """Memindai seluruh tagihan belum lunas melewati jatuh tempo, update status overdue & denda."""
        ref = as_of or date.today()
        policy = self.get_penalty_policy()

        unsettled = (
            self.db.execute(
                select(Billing)
                .options(joinedload(Billing.student))
                .where(Billing.status != BillingStatus.PAID.value)
            )
            .scalars()
            .all()
        )

        updated_items: list[dict[str, Any]] = []
        marked_overdue = 0

        for billing in unsettled:
            old_status = billing.status
            old_penalty = billing.penalty_amount

            if ref > billing.due_date and billing.remaining_amount > 0:
                new_penalty = self.calculate_penalty_for_billing(
                    billing, policy=policy, as_of=ref
                )
                billing.apply_penalty(new_penalty, as_of=ref)
                if old_status != BillingStatus.OVERDUE.value and billing.status == BillingStatus.OVERDUE.value:
                    marked_overdue += 1
                if billing.status != old_status or billing.penalty_amount != old_penalty:
                    updated_items.append(
                        {
                            "billing_id": billing.id,
                            "invoice_number": billing.invoice_number,
                            "nim": billing.nim,
                            "old_status": old_status,
                            "new_status": billing.status,
                            "old_penalty": old_penalty,
                            "new_penalty": billing.penalty_amount,
                            "days_overdue": billing.days_overdue(ref),
                            "new_total": billing.total,
                            "remaining_amount": billing.remaining_amount,
                        }
                    )
            else:
                billing.recalculate_status(as_of=ref)

        self.db.commit()

        return {
            "as_of": ref.isoformat(),
            "policy": policy.to_dict(),
            "checked_count": len(unsettled),
            "marked_overdue_count": marked_overdue,
            "updated_count": len(updated_items),
            "updated_billings": updated_items,
        }

    def list_billings(
        self,
        *,
        search: str | None = None,
        status: str | None = None,
        program_studi: str | None = None,
        semester: str | None = None,
        nim: str | None = None,
    ) -> list[dict[str, Any]]:
        query = (
            select(Billing)
            .options(joinedload(Billing.student))
            .join(Student, Billing.student_id == Student.id)
        )

        if status:
            query = query.where(Billing.status == status.strip().lower())
        if program_studi:
            query = query.where(Billing.program_studi == program_studi.strip())
        if semester:
            query = query.where(Billing.semester == semester.strip())
        if nim:
            query = query.where(Billing.nim == nim.strip())
        if search:
            pattern = f"%{search.strip()}%"
            query = query.where(
                (Billing.nim.ilike(pattern))
                | (Billing.invoice_number.ilike(pattern))
                | (Student.nama.ilike(pattern))
            )

        query = query.order_by(Billing.due_date.desc(), Billing.id.desc())
        billings = self.db.execute(query).scalars().all()
        return [b.to_dict(include_student=True) for b in billings]

    def get_billing_detail(self, billing_id: int) -> dict[str, Any]:
        billing = (
            self.db.execute(
                select(Billing)
                .options(
                    joinedload(Billing.student),
                    joinedload(Billing.payments),
                    joinedload(Billing.reminders),
                )
                .where(Billing.id == billing_id)
            )
            .unique()
            .scalar_one_or_none()
        )
        if billing is None:
            raise NotFoundError(f"Tagihan dengan ID {billing_id} tidak ditemukan.")

        detail = billing.to_dict(include_student=True)
        detail["student"] = billing.student.to_dict() if billing.student else None
        detail["payments"] = [p.to_dict() for p in billing.payments]
        detail["reminders"] = [r.to_dict() for r in billing.reminders]
        return detail
