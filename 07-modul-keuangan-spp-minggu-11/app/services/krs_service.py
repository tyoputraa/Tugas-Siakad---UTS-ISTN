from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.exceptions import KRSBlockedError, NotFoundError, ValidationError
from app.models.entities import Billing, BillingStatus, KRSSubmission, Student


class KRSService:
    """Service validasi kelayakan & pemblokiran KRS berdasarkan status tunggakan SPP."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def check_krs_eligibility(self, nim: str) -> dict[str, Any]:
        """Memeriksa apakah mahasiswa dengan NIM tertentu diperbolehkan mengisi KRS.

        Aturan:
        - Periksa seluruh billing milik mahasiswa.
        - Jika terdapat tagihan overdue atau sisa tunggakan (remaining_amount > 0 / belum paid),
          maka eligible=False dengan pesan 'Mahasiswa memiliki tunggakan SPP'.
        - Jika seluruh tagihan sudah lunas, eligible=True.
        """
        nim_clean = nim.strip()
        student = (
            self.db.execute(
                select(Student)
                .options(joinedload(Student.billings))
                .where(Student.nim == nim_clean)
            )
            .unique()
            .scalar_one_or_none()
        )
        if student is None:
            raise NotFoundError(f"Mahasiswa dengan NIM '{nim_clean}' tidak ditemukan.")

        unpaid_billings: list[Billing] = []
        overdue_count = 0
        total_arrears = 0

        for billing in student.billings:
            if billing.status != BillingStatus.PAID.value or billing.remaining_amount > 0:
                unpaid_billings.append(billing)
                total_arrears += int(billing.remaining_amount)
                if billing.status == BillingStatus.OVERDUE.value or billing.is_overdue():
                    overdue_count += 1

        if unpaid_billings:
            return {
                "nim": student.nim,
                "student_name": student.nama,
                "program_studi": student.program_studi,
                "eligible": False,
                "message": "Mahasiswa memiliki tunggakan SPP",
                "total_arrears": total_arrears,
                "overdue_count": overdue_count,
                "unpaid_count": len(unpaid_billings),
                "unpaid_billings": [b.to_dict(include_student=False) for b in unpaid_billings],
            }

        return {
            "nim": student.nim,
            "student_name": student.nama,
            "program_studi": student.program_studi,
            "eligible": True,
            "message": "Mahasiswa memenuhi syarat untuk mengisi KRS (seluruh SPP lunas)",
            "total_arrears": 0,
            "overdue_count": 0,
            "unpaid_count": 0,
            "unpaid_billings": [],
        }

    def list_all_eligibility(self) -> list[dict[str, Any]]:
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
        items = []
        for s in students:
            items.append(self.check_krs_eligibility(s.nim))
        return items

    def submit_krs(
        self,
        *,
        nim: str,
        semester: str,
        courses: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Simulasi pengisian KRS oleh modul akademik: otomatis menolak jika ada tunggakan SPP."""
        if not courses:
            raise ValidationError("Pilih minimal 1 mata kuliah untuk mengisi KRS.")

        eligibility = self.check_krs_eligibility(nim)
        if not eligibility["eligible"]:
            raise KRSBlockedError(
                eligibility["message"],
                details=eligibility,
            )

        student = self.db.execute(
            select(Student).where(Student.nim == nim.strip())
        ).scalar_one()

        total_sks = sum(int(c.get("sks", 3)) for c in courses)
        if total_sks > 24:
            raise ValidationError("Maksimal pengambilan SKS per semester adalah 24 SKS.")

        submission = KRSSubmission(
            student_id=student.id,
            nim=student.nim,
            semester=semester.strip(),
            courses_json=json.dumps(courses),
            total_sks=total_sks,
            status="approved",
            submitted_at=datetime.now(),
        )
        self.db.add(submission)
        self.db.commit()
        self.db.refresh(submission)
        return {
            "ok": True,
            "message": f"KRS semester {semester} untuk {student.nama} ({student.nim}) berhasil disimpan.",
            "submission": submission.to_dict(),
        }

    def list_submissions(self, nim: str | None = None) -> list[dict[str, Any]]:
        query = select(KRSSubmission).order_by(KRSSubmission.submitted_at.desc())
        if nim:
            query = query.where(KRSSubmission.nim == nim.strip())
        rows = self.db.execute(query).scalars().all()
        return [r.to_dict() for r in rows]
