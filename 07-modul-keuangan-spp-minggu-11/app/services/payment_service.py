from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.exceptions import DuplicateResourceError, NotFoundError, ValidationError
from app.models.entities import Billing, BillingStatus, Payment, PaymentMethod, PaymentStatus
from app.services.receipt_service import ReceiptService


class PaymentService:
    """Service pencatatan dan pemrosesan pembayaran SPP dengan transaksi database atomic."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.receipt_service = ReceiptService(db)

    def _resolve_payment_method(self, method: str) -> tuple[PaymentMethod | None, str]:
        cleaned = method.strip()
        if not cleaned:
            raise ValidationError("Metode pembayaran wajib dipilih.")

        pm = self.db.execute(
            select(PaymentMethod).where(
                (PaymentMethod.code == cleaned) | (PaymentMethod.name == cleaned)
            )
        ).scalar_one_or_none()

        if pm is not None:
            if not pm.is_active:
                raise ValidationError(f"Metode pembayaran '{pm.name}' sedang tidak aktif.")
            return pm, pm.name

        # Terima juga nama metode gateway standar (misal dari webhook eksternal)
        return None, cleaned

    def process_payment(
        self,
        billing_id: int,
        amount: int,
        method: str,
        *,
        transaction_id: str | None = None,
        source: str = "manual",
        notes: str | None = None,
        payment_date: datetime | None = None,
        as_of: date | None = None,
    ) -> dict[str, Any]:
        """Memproses pembayaran tagihan secara atomic (create payment + update billing + receipt).

        Aturan status:
        - Belum ada pembayaran: unpaid
        - Pembayaran < total (dan belum lewat due_date): partial
        - Pembayaran >= total: paid
        - Melewati due_date & belum lunas: overdue
        """
        if not isinstance(billing_id, int) or billing_id <= 0:
            raise ValidationError("billing_id tidak valid.")
        if not isinstance(amount, int) or amount <= 0:
            raise ValidationError("Nominal pembayaran harus lebih besar dari 0.")

        pm_obj, method_name = self._resolve_payment_method(method)
        tx_id = (
            transaction_id.strip()
            if transaction_id and transaction_id.strip()
            else f"PAY-{datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6].upper()}"
        )
        paid_at = payment_date or datetime.now()
        ref_date = as_of or paid_at.date()

        try:
            # Transaksi atomic: jika terjadi kegagalan di step mana pun, rollback seluruh perubahan
            with self.db.begin_nested():
                existing_tx = self.db.execute(
                    select(Payment).where(Payment.transaction_id == tx_id)
                ).scalar_one_or_none()
                if existing_tx is not None:
                    raise DuplicateResourceError(
                        f"Transaksi dengan transaction_id '{tx_id}' sudah tercatat sebelumnya."
                    )

                billing = (
                    self.db.execute(
                        select(Billing)
                        .options(joinedload(Billing.student))
                        .where(Billing.id == billing_id)
                    )
                    .unique()
                    .scalar_one_or_none()
                )
                if billing is None:
                    raise NotFoundError(f"Tagihan dengan ID {billing_id} tidak ditemukan.")

                if billing.status == BillingStatus.PAID.value and billing.remaining_amount <= 0:
                    raise ValidationError(
                        f"Tagihan {billing.invoice_number} sudah berstatus LUNAS."
                    )

                payment = Payment(
                    billing_id=billing.id,
                    payment_method_id=pm_obj.id if pm_obj else None,
                    transaction_id=tx_id,
                    amount=amount,
                    payment_method=method_name,
                    payment_date=paid_at,
                    status=PaymentStatus.SUCCESS.value,
                    source=source,
                    notes=notes,
                )
                self.db.add(payment)
                self.db.flush()  # Mendapatkan payment.id di dalam transaksi atomic

                billing.apply_payment(amount, as_of=ref_date)

                receipt = self.receipt_service.create_and_send_receipt(
                    payment=payment,
                    billing=billing,
                    student=billing.student,
                )
                self.db.flush()

            self.db.commit()
            self.db.refresh(payment)
            self.db.refresh(billing)
            self.db.refresh(receipt)

            return {
                "payment": payment.to_dict(),
                "billing": billing.to_dict(include_student=True),
                "receipt": receipt.to_dict(),
            }
        except Exception:
            self.db.rollback()
            raise

    def list_payments(
        self,
        *,
        search: str | None = None,
        method: str | None = None,
        source: str | None = None,
        nim: str | None = None,
    ) -> list[dict[str, Any]]:
        query = (
            select(Payment)
            .options(joinedload(Payment.billing).joinedload(Billing.student))
            .join(Billing, Payment.billing_id == Billing.id)
        )
        if nim:
            query = query.where(Billing.nim == nim.strip())
        if method:
            query = query.where(Payment.payment_method == method.strip())
        if source:
            query = query.where(Payment.source == source.strip())
        if search:
            pattern = f"%{search.strip()}%"
            query = query.where(
                (Payment.transaction_id.ilike(pattern))
                | (Billing.nim.ilike(pattern))
                | (Billing.invoice_number.ilike(pattern))
            )
        query = query.order_by(Payment.payment_date.desc(), Payment.id.desc())
        rows = self.db.execute(query).unique().scalars().all()
        return [p.to_dict() for p in rows]

    def list_payment_methods(self, active_only: bool = True) -> list[dict[str, Any]]:
        query = select(PaymentMethod)
        if active_only:
            query = query.where(PaymentMethod.is_active.is_(True))
        query = query.order_by(PaymentMethod.id.asc())
        methods = self.db.execute(query).scalars().all()
        return [m.to_dict() for m in methods]
