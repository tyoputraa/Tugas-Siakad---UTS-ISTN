from __future__ import annotations

import logging
import smtplib
from datetime import date, datetime
from email.message import EmailMessage
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.models.entities import Billing, BillingStatus, PaymentMethod, ReminderLog
from app.services.receipt_service import format_rupiah

logger = logging.getLogger("spp.reminder")


class ReminderService:
    """Service pengiriman reminder pembayaran otomatis (before_due, overdue, overdue_2_months)."""

    TYPE_BEFORE_DUE = "before_due"
    TYPE_OVERDUE = "overdue"
    TYPE_OVERDUE_2_MONTHS = "overdue_2_months"

    def __init__(self, db: Session) -> None:
        self.db = db
        self.settings = get_settings()

    def _get_payment_instructions(self) -> str:
        methods = (
            self.db.execute(
                select(PaymentMethod).where(PaymentMethod.is_active.is_(True))
            )
            .scalars()
            .all()
        )
        if not methods:
            return "Virtual Account / QRIS / Loket Keuangan Kampus"
        return ", ".join(m.name for m in methods)

    def build_reminder_template(
        self,
        *,
        billing: Billing,
        reminder_type: str,
        days_diff: int,
        payment_info: str,
    ) -> tuple[str, str]:
        """Menyusun subject & body pesan reminder lengkap sesuai ketentuan."""
        student = billing.student
        student_name = student.nama if student else billing.nim

        if reminder_type == self.TYPE_BEFORE_DUE:
            if days_diff == 0:
                urgency = "Jatuh tempo tagihan SPP Anda adalah HARI INI."
            else:
                urgency = f"Tagihan SPP Anda akan jatuh tempo dalam {days_diff} hari lagi."
            subject = f"[Pengingat Jatuh Tempo SPP] {billing.invoice_number} - {student_name}"
        elif reminder_type == self.TYPE_OVERDUE_2_MONTHS:
            urgency = (
                f"PERINGATAN TINGKAT LANJUT: Tagihan SPP Anda telah menunggak selama "
                f"{days_diff} hari (lebih dari 2 bulan). Akses pengisian KRS diblokir hingga pelunasan."
            )
            subject = f"[PERINGATAN TUNGGAKAN >2 BULAN] {billing.invoice_number} - {student_name}"
        else:
            urgency = (
                f"Tagihan SPP Anda telah melewati tanggal jatuh tempo selama {days_diff} hari. "
                f"Mohon segera lakukan pelunasan agar tidak menghambat pengisian KRS."
            )
            subject = f"[Tagihan SPP Overdue] {billing.invoice_number} - {student_name}"

        body = (
            f"Yth. {student_name} (NIM: {billing.nim}),\n\n"
            f"{urgency}\n\n"
            f"Rincian Tagihan SPP:\n"
            f"- Nama Mahasiswa     : {student_name}\n"
            f"- Nomor Tagihan      : {billing.invoice_number}\n"
            f"- Semester           : {billing.semester}\n"
            f"- Program Studi      : {billing.program_studi}\n"
            f"- Total Tagihan      : {format_rupiah(billing.total)}\n"
            f"- Sudah Dibayar      : {format_rupiah(billing.amount_paid)}\n"
            f"- Sisa Tagihan       : {format_rupiah(billing.remaining_amount)}\n"
            f"- Tanggal Jatuh Tempo: {billing.due_date.strftime('%d-%m-%Y')}\n\n"
            f"Informasi Pembayaran:\n"
            f"Pembayaran dapat dilakukan melalui: {payment_info}.\n"
            f"Gunakan Nomor Tagihan ({billing.invoice_number}) atau NIM ({billing.nim}) "
            f"sebagai referensi pembayaran pada Portal Keuangan Mahasiswa.\n\n"
            f"Hormat kami,\n"
            f"Bagian Keuangan Akademik"
        )
        return subject, body

    def _deliver_email_or_simulate(
        self, recipient_email: str, subject: str, body: str
    ) -> tuple[str, str]:
        if self.settings.smtp_configured:
            try:
                msg = EmailMessage()
                msg["Subject"] = subject
                msg["From"] = self.settings.smtp_from
                msg["To"] = recipient_email
                msg.set_content(body)
                with smtplib.SMTP(
                    self.settings.smtp_host, self.settings.smtp_port, timeout=10
                ) as smtp:
                    smtp.starttls()
                    smtp.login(self.settings.smtp_user, self.settings.smtp_password)
                    smtp.send_message(msg)
                return "smtp", "sent_smtp"
            except Exception as exc:  # pragma: no cover
                logger.warning("SMTP gagal, beralih ke simulasi email: %s", exc)
        return "email_simulation", "sent_simulated"

    def run_scheduled_reminders(self, as_of: date | None = None) -> dict[str, Any]:
        """Memindai seluruh tagihan belum lunas dan mengirim reminder tanpa duplikasi.

        Kategori reminder:
        1. before_due: jatuh tempo dalam 0..REMINDER_BEFORE_DUE_DAYS hari ke depan.
        2. overdue: melewati jatuh tempo 1..OVERDUE_LONG_DAYS hari.
        3. overdue_2_months: melewati jatuh tempo > OVERDUE_LONG_DAYS hari (> 60 hari).
        """
        ref = as_of or date.today()
        before_days = self.settings.reminder_before_due_days
        long_overdue_days = self.settings.overdue_long_days

        billings = (
            self.db.execute(
                select(Billing)
                .options(joinedload(Billing.student))
                .where(Billing.status != BillingStatus.PAID.value)
                .order_by(Billing.due_date.asc())
            )
            .unique()
            .scalars()
            .all()
        )

        existing_pairs = set(
            self.db.execute(
                select(ReminderLog.billing_id, ReminderLog.reminder_type)
            ).all()
        )

        payment_info = self._get_payment_instructions()
        sent_logs: list[ReminderLog] = []
        skipped_duplicate = 0
        counts_by_type = {
            self.TYPE_BEFORE_DUE: 0,
            self.TYPE_OVERDUE: 0,
            self.TYPE_OVERDUE_2_MONTHS: 0,
        }

        for billing in billings:
            if billing.remaining_amount <= 0:
                continue

            days_until_due = (billing.due_date - ref).days
            days_late = (ref - billing.due_date).days

            reminder_type: str | None = None
            diff_val = 0

            if 0 <= days_until_due <= before_days:
                reminder_type = self.TYPE_BEFORE_DUE
                diff_val = days_until_due
            elif days_late > long_overdue_days:
                reminder_type = self.TYPE_OVERDUE_2_MONTHS
                diff_val = days_late
            elif days_late >= 1:
                reminder_type = self.TYPE_OVERDUE
                diff_val = days_late

            if reminder_type is None:
                continue

            if (billing.id, reminder_type) in existing_pairs:
                skipped_duplicate += 1
                continue

            recipient = (
                billing.student.email
                if billing.student and billing.student.email
                else f"{billing.nim}@student.kampus.ac.id"
            )
            subject, message = self.build_reminder_template(
                billing=billing,
                reminder_type=reminder_type,
                days_diff=diff_val,
                payment_info=payment_info,
            )
            channel, status = self._deliver_email_or_simulate(recipient, subject, message)

            log = ReminderLog(
                billing_id=billing.id,
                nim=billing.nim,
                reminder_type=reminder_type,
                channel=channel,
                recipient_email=recipient,
                subject=subject,
                message=message,
                status=status,
                sent_at=datetime.now(),
            )
            self.db.add(log)
            existing_pairs.add((billing.id, reminder_type))
            sent_logs.append(log)
            counts_by_type[reminder_type] += 1
            logger.info(
                "Reminder [%s] terkirim untuk %s (%s) via %s",
                reminder_type,
                billing.nim,
                billing.invoice_number,
                channel,
            )

        self.db.commit()
        for item in sent_logs:
            self.db.refresh(item)

        return {
            "as_of": ref.isoformat(),
            "checked_billings": len(billings),
            "sent_count": len(sent_logs),
            "skipped_duplicate_count": skipped_duplicate,
            "breakdown": counts_by_type,
            "sent_reminders": [r.to_dict() for r in sent_logs],
        }

    def list_reminders(
        self,
        *,
        nim: str | None = None,
        reminder_type: str | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        query = (
            select(ReminderLog)
            .options(joinedload(ReminderLog.billing).joinedload(Billing.student))
            .order_by(ReminderLog.sent_at.desc(), ReminderLog.id.desc())
        )
        if nim:
            query = query.where(ReminderLog.nim == nim.strip())
        if reminder_type:
            query = query.where(ReminderLog.reminder_type == reminder_type.strip())
        query = query.limit(limit)
        rows = self.db.execute(query).unique().scalars().all()
        return [r.to_dict() for r in rows]
