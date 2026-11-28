from __future__ import annotations

import logging
import smtplib
from datetime import datetime
from email.message import EmailMessage
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.exceptions import NotFoundError
from app.models.entities import Billing, Payment, ReceiptLog, Student

logger = logging.getLogger("spp.receipt")


def format_rupiah(amount: int) -> str:
    return f"Rp{int(amount):,}".replace(",", ".")


class ReceiptService:
    """Service pembuat dan pengirim bukti pembayaran (receipt) via email atau simulasi."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.settings = get_settings()

    def build_receipt_number(self, payment_id: int, payment_date: datetime) -> str:
        return f"RCP-{payment_date.strftime('%Y%m%d')}-{payment_id:05d}"

    def build_receipt_body(
        self,
        *,
        receipt_number: str,
        payment: Payment,
        billing: Billing,
        student: Student,
    ) -> str:
        return (
            f"BUKTI PEMBAYARAN SPP MAHASISWA\n"
            f"=================================================\n"
            f"Nomor Kuitansi   : {receipt_number}\n"
            f"ID Transaksi     : {payment.transaction_id}\n"
            f"Tanggal Bayar    : {payment.payment_date.strftime('%d %B %Y %H:%M:%S')}\n"
            f"-------------------------------------------------\n"
            f"Nama Mahasiswa   : {student.nama}\n"
            f"NIM              : {student.nim}\n"
            f"Program Studi    : {student.program_studi}\n"
            f"Nomor Tagihan    : {billing.invoice_number}\n"
            f"Semester         : {billing.semester}\n"
            f"-------------------------------------------------\n"
            f"Metode Bayar     : {payment.payment_method} ({payment.source})\n"
            f"Jumlah Dibayar   : {format_rupiah(payment.amount)}\n"
            f"Total Tagihan    : {format_rupiah(billing.total)}\n"
            f"Total Terbayar   : {format_rupiah(billing.amount_paid)}\n"
            f"Sisa Tagihan     : {format_rupiah(billing.remaining_amount)}\n"
            f"Status Tagihan   : {billing.status.upper()}\n"
            f"=================================================\n"
            f"Terima kasih telah melakukan pembayaran SPP.\n"
            f"Bagian Keuangan Kampus"
        )

    def create_and_send_receipt(
        self,
        *,
        payment: Payment,
        billing: Billing,
        student: Student,
    ) -> ReceiptLog:
        """Membuat nomor receipt dan mengirimkannya lewat SMTP atau simulasi dalam transaksi aktif."""
        receipt_number = payment.receipt_number or self.build_receipt_number(
            payment.id, payment.payment_date
        )
        payment.receipt_number = receipt_number

        subject = f"[Bukti Pembayaran SPP] {receipt_number} - {billing.invoice_number}"
        body = self.build_receipt_body(
            receipt_number=receipt_number,
            payment=payment,
            billing=billing,
            student=student,
        )

        delivery_channel = "email_simulation"
        delivery_status = "sent_simulated"

        if self.settings.smtp_configured:
            try:
                msg = EmailMessage()
                msg["Subject"] = subject
                msg["From"] = self.settings.smtp_from
                msg["To"] = student.email
                msg.set_content(body)
                with smtplib.SMTP(self.settings.smtp_host, self.settings.smtp_port, timeout=10) as smtp:
                    smtp.starttls()
                    smtp.login(self.settings.smtp_user, self.settings.smtp_password)
                    smtp.send_message(msg)
                delivery_channel = "smtp"
                delivery_status = "sent_smtp"
            except Exception as exc:  # pragma: no cover - fallback when SMTP unreachable
                logger.warning("Gagal mengirim email SMTP, beralih ke simulasi: %s", exc)
                delivery_channel = "email_simulation"
                delivery_status = "sent_simulated"

        receipt_log = ReceiptLog(
            payment_id=payment.id,
            receipt_number=receipt_number,
            recipient_email=student.email,
            subject=subject,
            body=body,
            delivery_channel=delivery_channel,
            delivery_status=delivery_status,
            sent_at=datetime.now(),
        )
        self.db.add(receipt_log)
        logger.info(
            "Receipt %s dikirim ke %s via %s",
            receipt_number,
            student.email,
            delivery_channel,
        )
        return receipt_log

    def get_receipt_by_payment(self, payment_id: int) -> dict[str, Any]:
        receipt = (
            self.db.execute(
                select(ReceiptLog)
                .options(
                    joinedload(ReceiptLog.payment)
                    .joinedload(Payment.billing)
                    .joinedload(Billing.student)
                )
                .where(ReceiptLog.payment_id == payment_id)
            )
            .unique()
            .scalar_one_or_none()
        )
        if receipt is None:
            raise NotFoundError(f"Bukti pembayaran untuk payment ID {payment_id} tidak ditemukan.")

        data = receipt.to_dict()
        if receipt.payment:
            data["payment"] = receipt.payment.to_dict()
            if receipt.payment.billing:
                data["billing"] = receipt.payment.billing.to_dict(include_student=True)
        return data

    def list_receipts(self, nim: str | None = None) -> list[dict[str, Any]]:
        query = (
            select(ReceiptLog)
            .options(
                joinedload(ReceiptLog.payment)
                .joinedload(Payment.billing)
                .joinedload(Billing.student)
            )
            .order_by(ReceiptLog.sent_at.desc())
        )
        receipts = self.db.execute(query).unique().scalars().all()
        results = []
        for r in receipts:
            if nim and (
                not r.payment
                or not r.payment.billing
                or r.payment.billing.nim != nim
            ):
                continue
            item = r.to_dict()
            if r.payment:
                item["transaction_id"] = r.payment.transaction_id
                item["amount"] = r.payment.amount
                item["payment_method"] = r.payment.payment_method
                if r.payment.billing:
                    item["invoice_number"] = r.payment.billing.invoice_number
                    item["nim"] = r.payment.billing.nim
                    item["student_name"] = (
                        r.payment.billing.student.nama if r.payment.billing.student else None
                    )
            results.append(item)
        return results
