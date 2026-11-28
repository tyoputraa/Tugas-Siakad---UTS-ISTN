from __future__ import annotations

import csv
import io
import json
import logging
from collections import defaultdict
from datetime import date, datetime
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.exceptions import ValidationError
from app.models.entities import Billing, BillingStatus, Payment, PaymentStatus, Student
from app.services.receipt_service import format_rupiah

logger = logging.getLogger("spp.ai_report")


class FinancialReportService:
    """Service AI Financial Report: menganalisis data pembayaran CSV/DB dan menghasilkan JSON insight."""

    REQUIRED_CSV_COLUMNS = {"nim", "jumlah", "tanggal", "status"}

    def __init__(self, db: Session) -> None:
        self.db = db
        self.settings = get_settings()

    def export_payment_data_csv(self) -> str:
        """Mengekspor data transaksi & status tagihan aktual ke format CSV (nim,jumlah,tanggal,status)."""
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(["nim", "jumlah", "tanggal", "status"])

        payments = (
            self.db.execute(
                select(Payment)
                .options(joinedload(Payment.billing))
                .order_by(Payment.payment_date.asc())
            )
            .unique()
            .scalars()
            .all()
        )

        # Ekspor seluruh transaksi pembayaran berhasil
        for p in payments:
            if not p.billing:
                continue
            status_label = (
                "paid" if p.billing.status == BillingStatus.PAID.value else p.billing.status
            )
            writer.writerow(
                [
                    p.billing.nim,
                    int(p.amount),
                    p.payment_date.strftime("%Y-%m-%d"),
                    status_label,
                ]
            )

        # Sertakan juga tagihan yang belum memiliki pembayaran (unpaid/overdue) dengan jumlah sisa
        billings_no_payment = (
            self.db.execute(
                select(Billing).where(Billing.amount_paid == 0).order_by(Billing.due_date.asc())
            )
            .scalars()
            .all()
        )
        for b in billings_no_payment:
            writer.writerow(
                [
                    b.nim,
                    int(b.remaining_amount),
                    b.due_date.isoformat(),
                    b.status,
                ]
            )

        return buffer.getvalue()

    def _parse_date_flexible(self, raw: str) -> date | None:
        text = raw.strip()
        for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d"):
            try:
                return datetime.strptime(text[:19], fmt).date()
            except ValueError:
                continue
        try:
            return date.fromisoformat(text[:10])
        except ValueError:
            return None

    def _enhance_with_gemini(self, structured_metrics: dict[str, Any]) -> tuple[list[str], list[str], str] | None:
        """Opsional: memanggil Gemini API jika GEMINI_API_KEY tersedia untuk merangkum insight faktual."""
        api_key = self.settings.gemini_api_key.strip()
        if not api_key:
            return None

        prompt = (
            "Anda adalah analis keuangan kampus. Berdasarkan data faktual JSON di bawah ini, "
            "susun ringkasan eksekutif dalam Bahasa Indonesia tanpa mengarang angka baru. "
            "Kembalikan HANYA JSON valid dengan struktur: "
            '{"insights": [string], "recommendations": [string], "summary_text": string}.\n\n'
            f"DATA FAKTUAL:\n{json.dumps(structured_metrics, ensure_ascii=False)}"
        )
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.settings.gemini_model}:generateContent?key={api_key}"
        )
        try:
            with httpx.Client(timeout=15.0) as client:
                resp = client.post(
                    url,
                    json={
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {"responseMimeType": "application/json"},
                    },
                )
                resp.raise_for_status()
                body = resp.json()
                text = body["candidates"][0]["content"]["parts"][0]["text"]
                parsed = json.loads(text)
                insights = [str(i) for i in parsed.get("insights", []) if i]
                recs = [str(r) for r in parsed.get("recommendations", []) if r]
                summary_text = str(parsed.get("summary_text", ""))
                if insights or recs:
                    return insights, recs, summary_text
        except Exception as exc:  # pragma: no cover - graceful fallback
            logger.warning("Gemini API tidak dapat digunakan, fallback ke statistical analyzer: %s", exc)
        return None

    def generate_report_from_db(
        self, *, reference_month: str | None = None, as_of: date | None = None
    ) -> dict[str, Any]:
        """Menghasilkan AI Financial Report langsung dari data aktual database."""
        today = as_of or date.today()
        ref_month = reference_month or today.strftime("%Y-%m")

        billings = (
            self.db.execute(select(Billing).options(joinedload(Billing.student)))
            .unique()
            .scalars()
            .all()
        )
        payments = (
            self.db.execute(
                select(Payment)
                .options(joinedload(Payment.billing).joinedload(Billing.student))
                .where(Payment.status == PaymentStatus.SUCCESS.value)
            )
            .unique()
            .scalars()
            .all()
        )

        if not billings and not payments:
            return {
                "generated_at": datetime.now().isoformat(),
                "source": "database",
                "engine": "rule_based_statistical",
                "is_empty": True,
                "message": "Data tagihan dan pembayaran masih kosong. Silakan generate billing atau catat pembayaran terlebih dahulu.",
                "period": ref_month,
                "total_revenue": 0,
                "total_revenue_all_time": 0,
                "total_billed": 0,
                "total_outstanding": 0,
                "collection_rate": 0.0,
                "paid_student_rate": 0.0,
                "overdue_more_than_2_months_count": 0,
                "top_debtors": [],
                "overdue_students": [],
                "insights": [],
                "recommendations": [],
                "summary_text": "Belum ada data keuangan yang dapat dianalisis.",
            }

        # 1. Total revenue bulan referensi
        monthly_revenue = sum(
            int(p.amount)
            for p in payments
            if p.payment_date.strftime("%Y-%m") == ref_month
        )
        total_revenue_all_time = sum(int(p.amount) for p in payments)

        # 2. Collection rate finansial & persentase mahasiswa sudah bayar
        total_billed = sum(int(b.total) for b in billings)
        total_paid = sum(int(b.amount_paid) for b in billings)
        total_outstanding = sum(int(b.remaining_amount) for b in billings)
        collection_rate = (
            round((total_paid / total_billed) * 100.0, 2) if total_billed > 0 else 0.0
        )

        student_billing_map: dict[str, dict[str, Any]] = {}
        for b in billings:
            entry = student_billing_map.setdefault(
                b.nim,
                {
                    "nim": b.nim,
                    "student_name": b.student.nama if b.student else b.nim,
                    "program_studi": b.program_studi,
                    "total_billed": 0,
                    "total_paid": 0,
                    "total_arrears": 0,
                    "max_days_overdue": 0,
                    "overdue_billings": 0,
                },
            )
            entry["total_billed"] += int(b.total)
            entry["total_paid"] += int(b.amount_paid)
            entry["total_arrears"] += int(b.remaining_amount)
            days_late = b.days_overdue(today)
            if days_late > entry["max_days_overdue"]:
                entry["max_days_overdue"] = days_late
            if b.status == BillingStatus.OVERDUE.value or days_late > 0:
                entry["overdue_billings"] += 1

        total_billed_students = len(student_billing_map)
        students_with_payment = sum(
            1 for s in student_billing_map.values() if s["total_paid"] > 0
        )
        paid_student_rate = (
            round((students_with_payment / total_billed_students) * 100.0, 2)
            if total_billed_students > 0
            else 0.0
        )

        # 3. Top 10 mahasiswa dengan tunggakan terbesar
        debtors = [s for s in student_billing_map.values() if s["total_arrears"] > 0]
        debtors.sort(key=lambda x: (-x["total_arrears"], -x["max_days_overdue"], x["nim"]))
        top_debtors = debtors[:10]

        # 4. Mahasiswa dengan tunggakan > 2 bulan (> 60 hari)
        overdue_students = [
            s
            for s in debtors
            if s["max_days_overdue"] > self.settings.overdue_long_days
        ]
        overdue_students.sort(key=lambda x: (-x["max_days_overdue"], -x["total_arrears"]))

        # 5. Susun insights & recommendations faktual (rule-based)
        insights, recommendations, summary_text = self._build_factual_insights(
            period=ref_month,
            monthly_revenue=monthly_revenue,
            total_revenue_all_time=total_revenue_all_time,
            total_billed=total_billed,
            total_outstanding=total_outstanding,
            collection_rate=collection_rate,
            paid_student_rate=paid_student_rate,
            top_debtors=top_debtors,
            overdue_students=overdue_students,
        )
        engine_used = "rule_based_statistical"

        # Opsional: perkaya narasi dengan Gemini jika API key tersedia
        ai_enhanced = self._enhance_with_gemini(
            {
                "period": ref_month,
                "total_revenue": monthly_revenue,
                "total_revenue_all_time": total_revenue_all_time,
                "collection_rate": collection_rate,
                "paid_student_rate": paid_student_rate,
                "total_outstanding": total_outstanding,
                "overdue_more_than_2_months_count": len(overdue_students),
                "top_debtors": top_debtors[:5],
            }
        )
        if ai_enhanced:
            insights, recommendations, summary_text = ai_enhanced
            engine_used = f"gemini_ai ({self.settings.gemini_model})"

        return {
            "generated_at": datetime.now().isoformat(),
            "source": "database",
            "engine": engine_used,
            "is_empty": False,
            "message": "Laporan keuangan berhasil dianalisis dari data transaksi aktual.",
            "period": ref_month,
            "total_revenue": monthly_revenue,
            "total_revenue_all_time": total_revenue_all_time,
            "total_billed": total_billed,
            "total_outstanding": total_outstanding,
            "collection_rate": collection_rate,
            "paid_student_rate": paid_student_rate,
            "overdue_more_than_2_months_count": len(overdue_students),
            "top_debtors": top_debtors,
            "overdue_students": overdue_students,
            "insights": insights,
            "recommendations": recommendations,
            "summary_text": summary_text,
        }

    def generate_report_from_csv(
        self,
        csv_content: str,
        *,
        reference_month: str | None = None,
        as_of: date | None = None,
    ) -> dict[str, Any]:
        """Menganalisis data CSV payment_data dengan kolom: nim, jumlah, tanggal, status."""
        cleaned = csv_content.strip()
        if not cleaned:
            return {
                "generated_at": datetime.now().isoformat(),
                "source": "csv_upload",
                "engine": "rule_based_statistical",
                "is_empty": True,
                "message": "File atau input CSV kosong. Tidak ada data yang dapat dianalisis.",
                "period": reference_month or date.today().strftime("%Y-%m"),
                "total_revenue": 0,
                "total_revenue_all_time": 0,
                "total_billed": 0,
                "total_outstanding": 0,
                "collection_rate": 0.0,
                "paid_student_rate": 0.0,
                "overdue_more_than_2_months_count": 0,
                "top_debtors": [],
                "overdue_students": [],
                "insights": [],
                "recommendations": [],
                "summary_text": "Data CSV kosong.",
            }

        reader = csv.DictReader(io.StringIO(cleaned))
        if not reader.fieldnames:
            raise ValidationError("Header CSV tidak ditemukan.")

        normalized_headers = {h.strip().lower() for h in reader.fieldnames if h}
        missing = self.REQUIRED_CSV_COLUMNS - normalized_headers
        if missing:
            raise ValidationError(
                f"Kolom CSV wajib tidak lengkap: {', '.join(sorted(missing))}. "
                f"Kolom yang dibutuhkan: nim, jumlah, tanggal, status."
            )

        today = as_of or date.today()
        rows: list[dict[str, Any]] = []
        for idx, raw_row in enumerate(reader, start=2):
            row = {k.strip().lower(): (v.strip() if v else "") for k, v in raw_row.items() if k}
            if not any(row.values()):
                continue
            nim = row["nim"]
            if not nim:
                continue
            try:
                jumlah = int(float(row["jumlah"].replace(",", "").replace(".", "")))
            except ValueError as exc:
                raise ValidationError(
                    f"Baris {idx}: nilai kolom 'jumlah' ('{row['jumlah']}') tidak valid."
                ) from exc
            parsed_date = self._parse_date_flexible(row["tanggal"])
            if parsed_date is None:
                raise ValidationError(
                    f"Baris {idx}: format kolom 'tanggal' ('{row['tanggal']}') tidak valid. Gunakan YYYY-MM-DD."
                )
            status = row["status"].lower()
            rows.append(
                {
                    "nim": nim,
                    "jumlah": max(0, jumlah),
                    "tanggal": parsed_date,
                    "status": status,
                }
            )

        if not rows:
            return {
                "generated_at": datetime.now().isoformat(),
                "source": "csv_upload",
                "engine": "rule_based_statistical",
                "is_empty": True,
                "message": "CSV tidak memiliki baris transaksi yang valid.",
                "period": reference_month or today.strftime("%Y-%m"),
                "total_revenue": 0,
                "total_revenue_all_time": 0,
                "total_billed": 0,
                "total_outstanding": 0,
                "collection_rate": 0.0,
                "paid_student_rate": 0.0,
                "overdue_more_than_2_months_count": 0,
                "top_debtors": [],
                "overdue_students": [],
                "insights": [],
                "recommendations": [],
                "summary_text": "Tidak ada baris data dalam CSV.",
            }

        # Lookup nama/prodi mahasiswa jika ada di database
        student_lookup = {
            s.nim: s for s in self.db.execute(select(Student)).scalars().all()
        }

        ref_month = reference_month or today.strftime("%Y-%m")
        paid_statuses = {"paid", "success", "lunas", "settlement", "partial"}
        arrears_statuses = {"unpaid", "overdue", "menunggak", "tunggakan", "failed", "pending"}

        monthly_revenue = 0
        total_revenue_all_time = 0
        total_outstanding = 0
        debtor_map: dict[str, dict[str, Any]] = {}
        paid_nims: set[str] = set()
        all_nims: set[str] = set()

        for item in rows:
            nim = item["nim"]
            amt = item["jumlah"]
            dt = item["tanggal"]
            st = item["status"]
            all_nims.add(nim)

            student_obj = student_lookup.get(nim)
            student_name = student_obj.nama if student_obj else f"Mahasiswa {nim}"
            prodi = student_obj.program_studi if student_obj else "-"

            if st in paid_statuses:
                total_revenue_all_time += amt
                paid_nims.add(nim)
                if dt.strftime("%Y-%m") == ref_month:
                    monthly_revenue += amt
            elif st in arrears_statuses:
                total_outstanding += amt
                days_late = max(0, (today - dt).days)
                entry = debtor_map.setdefault(
                    nim,
                    {
                        "nim": nim,
                        "student_name": student_name,
                        "program_studi": prodi,
                        "total_arrears": 0,
                        "max_days_overdue": 0,
                        "overdue_billings": 0,
                    },
                )
                entry["total_arrears"] += amt
                entry["max_days_overdue"] = max(entry["max_days_overdue"], days_late)
                if st == "overdue" or days_late > 0:
                    entry["overdue_billings"] += 1

        total_billed = total_revenue_all_time + total_outstanding
        collection_rate = (
            round((total_revenue_all_time / total_billed) * 100.0, 2)
            if total_billed > 0
            else 0.0
        )
        paid_student_rate = (
            round((len(paid_nims) / len(all_nims)) * 100.0, 2) if all_nims else 0.0
        )

        debtors = list(debtor_map.values())
        debtors.sort(key=lambda x: (-x["total_arrears"], -x["max_days_overdue"], x["nim"]))
        top_debtors = debtors[:10]

        overdue_students = [
            d for d in debtors if d["max_days_overdue"] > self.settings.overdue_long_days
        ]

        insights, recommendations, summary_text = self._build_factual_insights(
            period=ref_month,
            monthly_revenue=monthly_revenue,
            total_revenue_all_time=total_revenue_all_time,
            total_billed=total_billed,
            total_outstanding=total_outstanding,
            collection_rate=collection_rate,
            paid_student_rate=paid_student_rate,
            top_debtors=top_debtors,
            overdue_students=overdue_students,
        )
        engine_used = "rule_based_statistical"

        ai_enhanced = self._enhance_with_gemini(
            {
                "period": ref_month,
                "rows_analyzed": len(rows),
                "total_revenue": monthly_revenue,
                "collection_rate": collection_rate,
                "paid_student_rate": paid_student_rate,
                "total_outstanding": total_outstanding,
                "overdue_more_than_2_months_count": len(overdue_students),
                "top_debtors": top_debtors[:5],
            }
        )
        if ai_enhanced:
            insights, recommendations, summary_text = ai_enhanced
            engine_used = f"gemini_ai ({self.settings.gemini_model})"

        return {
            "generated_at": datetime.now().isoformat(),
            "source": "csv_upload",
            "rows_analyzed": len(rows),
            "engine": engine_used,
            "is_empty": False,
            "message": f"Berhasil menganalisis {len(rows)} baris data CSV pembayaran.",
            "period": ref_month,
            "total_revenue": monthly_revenue,
            "total_revenue_all_time": total_revenue_all_time,
            "total_billed": total_billed,
            "total_outstanding": total_outstanding,
            "collection_rate": collection_rate,
            "paid_student_rate": paid_student_rate,
            "overdue_more_than_2_months_count": len(overdue_students),
            "top_debtors": top_debtors,
            "overdue_students": overdue_students,
            "insights": insights,
            "recommendations": recommendations,
            "summary_text": summary_text,
        }

    def _build_factual_insights(
        self,
        *,
        period: str,
        monthly_revenue: int,
        total_revenue_all_time: int,
        total_billed: int,
        total_outstanding: int,
        collection_rate: float,
        paid_student_rate: float,
        top_debtors: list[dict[str, Any]],
        overdue_students: list[dict[str, Any]],
    ) -> tuple[list[str], list[str], str]:
        insights = [
            f"Total revenue periode {period} tercatat sebesar {format_rupiah(monthly_revenue)} "
            f"(akumulasi total penerimaan: {format_rupiah(total_revenue_all_time)}).",
            f"Collection rate mencapai {collection_rate}% dari total tagihan {format_rupiah(total_billed)}, "
            f"dengan {paid_student_rate}% mahasiswa telah melakukan pembayaran.",
            f"Total piutang/tunggakan yang belum tertagih saat ini sebesar {format_rupiah(total_outstanding)}.",
        ]

        if top_debtors:
            top = top_debtors[0]
            insights.append(
                f"Tunggakan individual tertinggi dimiliki oleh {top['student_name']} ({top['nim']}) "
                f"sebesar {format_rupiah(top['total_arrears'])}."
            )

        overdue_count = len(overdue_students)
        if overdue_count > 0:
            insights.append(
                f"Terdapat {overdue_count} mahasiswa dengan keterlambatan pembayaran lebih dari 2 bulan (>60 hari)."
            )
        else:
            insights.append(
                "Tidak terdapat mahasiswa dengan keterlambatan pembayaran melebihi 2 bulan."
            )

        recommendations: list[str] = []
        if overdue_count > 0:
            recommendations.append(
                f"Kirim reminder ke {overdue_count} mahasiswa dengan tunggakan lebih dari 2 bulan"
            )
            recommendations.append(
                "Aktifkan pemblokiran KRS otomatis dan jadwalkan konseling pembayaran bagi mahasiswa menunggak >60 hari."
            )
        if collection_rate < 80.0 and total_outstanding > 0:
            recommendations.append(
                f"Collection rate ({collection_rate}%) masih di bawah target 80%; kirimkan pengingat cicilan dan tawarkan metode pembayaran Virtual Account/QRIS."
            )
        elif total_outstanding > 0:
            recommendations.append(
                f"Pertahankan collection rate ({collection_rate}%) dengan mengirim pengingat berkala H-3 jatuh tempo kepada mahasiswa berstatus unpaid/partial."
            )
        else:
            recommendations.append(
                "Seluruh tagihan telah lunas 100%. Siapkan jadwal generate tagihan untuk semester berikutnya."
            )

        summary_text = (
            f"Periode {period}: Revenue {format_rupiah(monthly_revenue)}, "
            f"Collection Rate {collection_rate}%, Tunggakan {format_rupiah(total_outstanding)}, "
            f"{overdue_count} mahasiswa menunggak >2 bulan."
        )
        return insights, recommendations, summary_text
