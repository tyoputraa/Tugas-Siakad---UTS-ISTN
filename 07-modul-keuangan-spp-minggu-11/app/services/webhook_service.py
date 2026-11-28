from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.exceptions import InvalidSignatureError, NotFoundError, ValidationError
from app.models.entities import Billing, Payment, WebhookLog
from app.security import compute_webhook_signature, verify_webhook_signature
from app.services.payment_service import PaymentService


class PaymentWebhookService:
    """Service penerima dan simulator webhook payment gateway dengan signature & idempotency."""

    SUCCESS_STATUSES = {"success", "paid", "settlement", "captured"}

    def __init__(self, db: Session) -> None:
        self.db = db
        self.settings = get_settings()
        self.payment_service = PaymentService(db)

    def _log_webhook(
        self,
        *,
        transaction_id: str,
        billing_id: int | None,
        payload: dict[str, Any],
        signature_valid: bool,
        http_status: int,
        result_status: str,
        message: str,
    ) -> WebhookLog:
        log = WebhookLog(
            transaction_id=transaction_id,
            billing_id=billing_id,
            payload_json=json.dumps(payload, default=str),
            signature_valid=signature_valid,
            http_status=http_status,
            result_status=result_status,
            response_message=message,
            received_at=datetime.now(),
        )
        self.db.add(log)
        self.db.commit()
        self.db.refresh(log)
        return log

    def handle_webhook(
        self,
        payload: dict[str, Any],
        *,
        header_signature: str | None = None,
    ) -> dict[str, Any]:
        """Memproses payload webhook payment gateway secara aman dan idempoten.

        Langkah:
        1. Validasi field dasar (transaction_id, billing_id, amount, status)
        2. Verifikasi HMAC-SHA256 signature (dari payload['signature'] atau header X-Webhook-Signature)
        3. Cek idempotency berdasarkan transaction_id
        4. Periksa status transaksi gateway
        5. Panggil PaymentService.process_payment()
        6. Catat audit log dan kembalikan respon 200 OK
        """
        transaction_id = str(payload.get("transaction_id", "")).strip()
        raw_billing_id = payload.get("billing_id")
        raw_amount = payload.get("amount")
        status_str = str(payload.get("status", "")).strip().lower()
        payment_method = str(
            payload.get("payment_method") or "Virtual Account BCA"
        ).strip()
        provided_signature = str(
            header_signature or payload.get("signature") or ""
        ).strip()

        if not transaction_id:
            self._log_webhook(
                transaction_id="",
                billing_id=None,
                payload=payload,
                signature_valid=False,
                http_status=400,
                result_status="error",
                message="transaction_id wajib diisi.",
            )
            raise ValidationError("transaction_id wajib diisi.")

        try:
            billing_id = int(raw_billing_id)
            amount = int(raw_amount)
        except (TypeError, ValueError) as exc:
            self._log_webhook(
                transaction_id=transaction_id,
                billing_id=None,
                payload=payload,
                signature_valid=False,
                http_status=400,
                result_status="error",
                message="billing_id dan amount harus berupa angka bulat valid.",
            )
            raise ValidationError(
                "billing_id dan amount harus berupa angka bulat valid."
            ) from exc

        if billing_id <= 0 or amount <= 0:
            self._log_webhook(
                transaction_id=transaction_id,
                billing_id=billing_id,
                payload=payload,
                signature_valid=False,
                http_status=400,
                result_status="error",
                message="billing_id dan amount harus lebih besar dari 0.",
            )
            raise ValidationError("billing_id dan amount harus lebih besar dari 0.")

        # 1. Verifikasi signature
        is_valid_sig = verify_webhook_signature(
            transaction_id=transaction_id,
            billing_id=billing_id,
            amount=amount,
            status=status_str,
            provided_signature=provided_signature,
        )
        if not is_valid_sig:
            self._log_webhook(
                transaction_id=transaction_id,
                billing_id=billing_id,
                payload=payload,
                signature_valid=False,
                http_status=401,
                result_status="invalid_signature",
                message="Signature webhook tidak valid.",
            )
            raise InvalidSignatureError("Signature webhook tidak valid.")

        # 2. Idempotency check: jika transaction_id sudah pernah sukses diproses, tidak boleh dobel
        existing_payment = (
            self.db.execute(
                select(Payment)
                .options(joinedload(Payment.billing).joinedload(Billing.student))
                .where(Payment.transaction_id == transaction_id)
            )
            .unique()
            .scalar_one_or_none()
        )
        if existing_payment is not None:
            msg = (
                f"Webhook untuk transaksi {transaction_id} sudah pernah diproses "
                f"(idempotent, tidak dicatat ulang)."
            )
            self._log_webhook(
                transaction_id=transaction_id,
                billing_id=billing_id,
                payload=payload,
                signature_valid=True,
                http_status=200,
                result_status="duplicate_idempotent",
                message=msg,
            )
            return {
                "ok": True,
                "idempotent": True,
                "message": msg,
                "transaction_id": transaction_id,
                "payment": existing_payment.to_dict(),
                "billing": (
                    existing_payment.billing.to_dict(include_student=True)
                    if existing_payment.billing
                    else None
                ),
            }

        # 3. Validasi keberadaan billing
        billing = self.db.get(Billing, billing_id)
        if billing is None:
            msg = f"Tagihan dengan billing_id={billing_id} tidak ditemukan."
            self._log_webhook(
                transaction_id=transaction_id,
                billing_id=billing_id,
                payload=payload,
                signature_valid=True,
                http_status=404,
                result_status="error",
                message=msg,
            )
            raise NotFoundError(msg)

        # 4. Periksa status transaksi dari payment gateway
        if status_str not in self.SUCCESS_STATUSES:
            msg = (
                f"Notifikasi webhook diterima dengan status '{status_str}'. "
                f"Tagihan tidak diubah karena transaksi belum berhasil."
            )
            self._log_webhook(
                transaction_id=transaction_id,
                billing_id=billing_id,
                payload=payload,
                signature_valid=True,
                http_status=200,
                result_status="ignored_status",
                message=msg,
            )
            return {
                "ok": True,
                "idempotent": False,
                "ignored": True,
                "message": msg,
                "transaction_id": transaction_id,
                "billing": billing.to_dict(include_student=False),
            }

        # 5. Proses pembayaran melalui PaymentService (atomic transaction + receipt)
        result = self.payment_service.process_payment(
            billing_id=billing_id,
            amount=amount,
            method=payment_method,
            transaction_id=transaction_id,
            source="webhook",
            notes=f"Pembayaran otomatis via Payment Gateway Webhook ({transaction_id})",
        )

        msg = (
            f"Pembayaran webhook {transaction_id} sebesar Rp{amount:,} berhasil diproses. "
            f"Status tagihan kini: {result['billing']['status'].upper()}."
        )
        self._log_webhook(
            transaction_id=transaction_id,
            billing_id=billing_id,
            payload=payload,
            signature_valid=True,
            http_status=200,
            result_status="processed",
            message=msg,
        )

        return {
            "ok": True,
            "idempotent": False,
            "message": msg,
            "transaction_id": transaction_id,
            "payment": result["payment"],
            "billing": result["billing"],
            "receipt": result["receipt"],
        }

    def simulate_gateway_payment(
        self,
        *,
        billing_id: int,
        amount: int,
        payment_method: str = "Virtual Account BCA",
        status: str = "success",
        transaction_id: str | None = None,
    ) -> dict[str, Any]:
        """Menghasilkan payload bertanda tangan HMAC valid lalu memanggil handle_webhook()."""
        tx_id = (
            transaction_id.strip()
            if transaction_id and transaction_id.strip()
            else f"TRX-GW-{datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:5].upper()}"
        )
        signature = compute_webhook_signature(
            transaction_id=tx_id,
            billing_id=billing_id,
            amount=amount,
            status=status,
        )
        payload = {
            "transaction_id": tx_id,
            "billing_id": billing_id,
            "amount": amount,
            "status": status,
            "payment_method": payment_method,
            "signature": signature,
        }
        response = self.handle_webhook(payload)
        response["payload_sent"] = payload
        return response

    def build_sample_webhook_payload(
        self,
        *,
        billing_id: int,
        amount: int,
        status: str = "success",
        payment_method: str = "Virtual Account BCA",
        transaction_id: str | None = None,
    ) -> dict[str, Any]:
        tx_id = transaction_id or f"TRX-CURL-{datetime.now().strftime('%Y%m%d%H%M%S')}"
        signature = compute_webhook_signature(
            transaction_id=tx_id,
            billing_id=billing_id,
            amount=amount,
            status=status,
        )
        payload = {
            "transaction_id": tx_id,
            "billing_id": billing_id,
            "amount": amount,
            "status": status,
            "payment_method": payment_method,
            "signature": signature,
        }
        return {
            "payload": payload,
            "canonical_string": f"{tx_id}|{billing_id}|{amount}|{status.lower()}",
            "curl_bash": (
                f'curl -X POST http://127.0.0.1:{self.settings.app_port}/payment/webhook \\\n'
                f'  -H "Content-Type: application/json" \\\n'
                f"  -d '{json.dumps(payload)}'"
            ),
            "curl_powershell": (
                f'curl.exe -X POST http://127.0.0.1:{self.settings.app_port}/payment/webhook '
                f'-H "Content-Type: application/json" '
                f'-d "{json.dumps(payload).replace(chr(34), chr(92) + chr(34))}"'
            ),
        }

    def list_webhook_logs(self, limit: int = 50) -> list[dict[str, Any]]:
        logs = (
            self.db.execute(
                select(WebhookLog)
                .order_by(WebhookLog.received_at.desc(), WebhookLog.id.desc())
                .limit(limit)
            )
            .scalars()
            .all()
        )
        return [log.to_dict() for log in logs]
