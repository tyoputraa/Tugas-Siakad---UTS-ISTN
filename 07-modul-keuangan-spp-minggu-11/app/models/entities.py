from __future__ import annotations

from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class BillingStatus(StrEnum):
    UNPAID = "unpaid"
    PARTIAL = "partial"
    PAID = "paid"
    OVERDUE = "overdue"


class PaymentStatus(StrEnum):
    SUCCESS = "success"
    PENDING = "pending"
    FAILED = "failed"


class Student(Base):
    """Entitas Mahasiswa yang menjadi subjek tagihan SPP dan pengecekan KRS."""

    __tablename__ = "students"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nim: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    nama: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(150), nullable=False)
    program_studi: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    angkatan: Mapped[int] = mapped_column(Integer, nullable=False, default=2024)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now()
    )

    billings: Mapped[list["Billing"]] = relationship(
        "Billing",
        back_populates="student",
        cascade="all, delete-orphan",
        foreign_keys="Billing.student_id",
    )
    krs_submissions: Mapped[list["KRSSubmission"]] = relationship(
        "KRSSubmission",
        back_populates="student",
        cascade="all, delete-orphan",
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "nim": self.nim,
            "nama": self.nama,
            "email": self.email,
            "program_studi": self.program_studi,
            "angkatan": self.angkatan,
            "is_active": self.is_active,
        }


class User(Base):
    """Entitas akun pengguna untuk login Admin Keuangan atau Mahasiswa."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="mahasiswa")
    student_nim: Mapped[str | None] = mapped_column(
        String(32), ForeignKey("students.nim", ondelete="SET NULL"), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "username": self.username,
            "full_name": self.full_name,
            "role": self.role,
            "student_nim": self.student_nim,
            "is_active": self.is_active,
        }


class SemesterConfig(Base):
    """Konfigurasi semester akademik untuk penjadwalan dan generate billing otomatis."""

    __tablename__ = "semester_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    due_days: Mapped[int] = mapped_column(Integer, nullable=False, default=14)
    is_current: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "code": self.code,
            "name": self.name,
            "start_date": self.start_date.isoformat(),
            "due_days": self.due_days,
            "is_current": self.is_current,
        }


class PaymentMethod(Base):
    """Tabel payment_method: menyimpan daftar metode pembayaran yang tersedia."""

    __tablename__ = "payment_method"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )

    payments: Mapped[list["Payment"]] = relationship("Payment", back_populates="method_ref")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "code": self.code,
            "name": self.name,
            "description": self.description,
            "is_active": self.is_active,
        }


class Billing(Base):
    """Tabel billing: menyimpan data tagihan SPP mahasiswa per semester.

    Menerapkan prinsip encapsulation: seluruh perubahan status, sisa tagihan,
    denda, dan perhitungan hari keterlambatan dikelola melalui domain methods.
    """

    __tablename__ = "billing"
    __table_args__ = (
        UniqueConstraint("nim", "semester", name="uq_billing_nim_semester"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    invoice_number: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)
    student_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    nim: Mapped[str] = mapped_column(
        String(32), ForeignKey("students.nim", ondelete="CASCADE"), nullable=False, index=True
    )
    semester: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    program_studi: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    base_amount: Mapped[int] = mapped_column(Integer, nullable=False)
    penalty_amount: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total: Mapped[int] = mapped_column(Integer, nullable=False)
    amount_paid: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    remaining_amount: Mapped[int] = mapped_column(Integer, nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=BillingStatus.UNPAID.value, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now()
    )

    student: Mapped["Student"] = relationship(
        "Student", back_populates="billings", foreign_keys=[student_id]
    )
    payments: Mapped[list["Payment"]] = relationship(
        "Payment",
        back_populates="billing",
        cascade="all, delete-orphan",
        order_by="Payment.payment_date.desc()",
    )
    reminders: Mapped[list["ReminderLog"]] = relationship(
        "ReminderLog",
        back_populates="billing",
        cascade="all, delete-orphan",
        order_by="ReminderLog.sent_at.desc()",
    )

    def days_overdue(self, as_of: date | None = None) -> int:
        ref = as_of or date.today()
        if self.remaining_amount <= 0 or self.status == BillingStatus.PAID.value:
            return 0
        delta = (ref - self.due_date).days
        return max(0, delta)

    def is_overdue(self, as_of: date | None = None) -> bool:
        return self.days_overdue(as_of) > 0

    @property
    def is_settled(self) -> bool:
        return self.remaining_amount <= 0 and self.status == BillingStatus.PAID.value

    def recalculate_status(self, as_of: date | None = None) -> str:
        """Memperbarui total, sisa tagihan, dan status billing berdasarkan transaksi & due_date."""
        ref = as_of or date.today()
        self.total = int(self.base_amount) + int(self.penalty_amount)
        self.remaining_amount = max(0, self.total - int(self.amount_paid))

        if self.amount_paid >= self.total and self.total > 0:
            self.status = BillingStatus.PAID.value
        elif ref > self.due_date and self.remaining_amount > 0:
            self.status = BillingStatus.OVERDUE.value
        elif self.amount_paid > 0:
            self.status = BillingStatus.PARTIAL.value
        else:
            self.status = BillingStatus.UNPAID.value

        self.updated_at = datetime.now()
        return self.status

    def apply_payment(self, amount: int, as_of: date | None = None) -> str:
        """Mencatat penambahan jumlah pembayaran ke tagihan ini secara terenkapsulasi."""
        if amount <= 0:
            raise ValueError("Nominal pembayaran harus lebih besar dari 0.")
        self.amount_paid = int(self.amount_paid) + int(amount)
        return self.recalculate_status(as_of=as_of)

    def apply_penalty(self, new_penalty: int, as_of: date | None = None) -> int:
        """Menerapkan nominal denda keterlambatan (idempoten, tidak mengurangi denda yang sudah ada kecuali dikonfigurasi)."""
        sanitized = max(0, int(new_penalty))
        if self.status == BillingStatus.PAID.value and self.remaining_amount <= 0:
            return self.penalty_amount
        self.penalty_amount = sanitized
        self.recalculate_status(as_of=as_of)
        return self.penalty_amount

    def to_dict(self, include_student: bool = True, as_of: date | None = None) -> dict:
        data = {
            "id": self.id,
            "invoice_number": self.invoice_number,
            "student_id": self.student_id,
            "nim": self.nim,
            "semester": self.semester,
            "program_studi": self.program_studi,
            "base_amount": self.base_amount,
            "penalty_amount": self.penalty_amount,
            "total": self.total,
            "amount_paid": self.amount_paid,
            "remaining_amount": self.remaining_amount,
            "due_date": self.due_date.isoformat(),
            "status": self.status,
            "days_overdue": self.days_overdue(as_of),
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_student and self.student is not None:
            data["student_name"] = self.student.nama
            data["student_email"] = self.student.email
        return data


class Payment(Base):
    """Tabel payment: menyimpan riwayat transaksi pembayaran mahasiswa."""

    __tablename__ = "payment"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    billing_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("billing.id", ondelete="CASCADE"), nullable=False, index=True
    )
    payment_method_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("payment_method.id", ondelete="SET NULL"), nullable=True
    )
    transaction_id: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    amount: Mapped[int] = mapped_column(Integer, nullable=False)
    payment_method: Mapped[str] = mapped_column(String(100), nullable=False)
    payment_date: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now, index=True
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=PaymentStatus.SUCCESS.value, index=True
    )
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="manual")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    receipt_number: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )

    billing: Mapped["Billing"] = relationship("Billing", back_populates="payments")
    method_ref: Mapped["PaymentMethod | None"] = relationship(
        "PaymentMethod", back_populates="payments"
    )
    receipt: Mapped["ReceiptLog | None"] = relationship(
        "ReceiptLog",
        back_populates="payment",
        uselist=False,
        cascade="all, delete-orphan",
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "billing_id": self.billing_id,
            "invoice_number": self.billing.invoice_number if self.billing else None,
            "nim": self.billing.nim if self.billing else None,
            "student_name": self.billing.student.nama
            if self.billing and self.billing.student
            else None,
            "semester": self.billing.semester if self.billing else None,
            "program_studi": self.billing.program_studi if self.billing else None,
            "transaction_id": self.transaction_id,
            "amount": self.amount,
            "payment_method": self.payment_method,
            "payment_method_id": self.payment_method_id,
            "payment_date": self.payment_date.isoformat() if self.payment_date else None,
            "status": self.status,
            "source": self.source,
            "notes": self.notes,
            "receipt_number": self.receipt_number,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class ReminderLog(Base):
    """Riwayat reminder pembayaran otomatis agar tidak terkirim berulang untuk tipe yang sama."""

    __tablename__ = "reminder_log"
    __table_args__ = (
        UniqueConstraint("billing_id", "reminder_type", name="uq_reminder_billing_type"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    billing_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("billing.id", ondelete="CASCADE"), nullable=False, index=True
    )
    nim: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    reminder_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    channel: Mapped[str] = mapped_column(String(40), nullable=False, default="email_simulation")
    recipient_email: Mapped[str] = mapped_column(String(150), nullable=False)
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="sent_simulated")
    sent_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)

    billing: Mapped["Billing"] = relationship("Billing", back_populates="reminders")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "billing_id": self.billing_id,
            "invoice_number": self.billing.invoice_number if self.billing else None,
            "nim": self.nim,
            "student_name": self.billing.student.nama
            if self.billing and self.billing.student
            else None,
            "reminder_type": self.reminder_type,
            "channel": self.channel,
            "recipient_email": self.recipient_email,
            "subject": self.subject,
            "message": self.message,
            "status": self.status,
            "sent_at": self.sent_at.isoformat() if self.sent_at else None,
        }


class ReceiptLog(Base):
    """Log bukti pembayaran (receipt) yang dikirim via email/simulasi setelah transaksi berhasil."""

    __tablename__ = "receipt_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    payment_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("payment.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    receipt_number: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    recipient_email: Mapped[str] = mapped_column(String(150), nullable=False)
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    delivery_channel: Mapped[str] = mapped_column(String(40), nullable=False, default="email_simulation")
    delivery_status: Mapped[str] = mapped_column(String(40), nullable=False, default="sent_simulated")
    sent_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)

    payment: Mapped["Payment"] = relationship("Payment", back_populates="receipt")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "payment_id": self.payment_id,
            "receipt_number": self.receipt_number,
            "recipient_email": self.recipient_email,
            "subject": self.subject,
            "body": self.body,
            "delivery_channel": self.delivery_channel,
            "delivery_status": self.delivery_status,
            "sent_at": self.sent_at.isoformat() if self.sent_at else None,
        }


class WebhookLog(Base):
    """Audit trail notifikasi payment gateway webhook untuk keamanan dan pengujian idempotency."""

    __tablename__ = "webhook_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    transaction_id: Mapped[str] = mapped_column(String(80), index=True, nullable=False, default="")
    billing_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    signature_valid: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    http_status: Mapped[int] = mapped_column(Integer, nullable=False, default=200)
    result_status: Mapped[str] = mapped_column(String(40), nullable=False)
    response_message: Mapped[str] = mapped_column(Text, nullable=False)
    received_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "transaction_id": self.transaction_id,
            "billing_id": self.billing_id,
            "payload_json": self.payload_json,
            "signature_valid": self.signature_valid,
            "http_status": self.http_status,
            "result_status": self.result_status,
            "response_message": self.response_message,
            "received_at": self.received_at.isoformat() if self.received_at else None,
        }


class SystemSetting(Base):
    """Pengaturan dinamis aplikasi (misal konfigurasi denda keterlambatan) yang disimpan di DB."""

    __tablename__ = "system_settings"

    key: Mapped[str] = mapped_column(String(80), primary_key=True)
    value: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now()
    )


class KRSSubmission(Base):
    """Catatan pengisian KRS mahasiswa (hanya berhasil jika tidak ada tunggakan SPP)."""

    __tablename__ = "krs_submissions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    nim: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    semester: Mapped[str] = mapped_column(String(32), nullable=False)
    courses_json: Mapped[str] = mapped_column(Text, nullable=False)
    total_sks: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="approved")
    submitted_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)

    student: Mapped["Student"] = relationship("Student", back_populates="krs_submissions")

    def to_dict(self) -> dict:
        import json

        return {
            "id": self.id,
            "nim": self.nim,
            "semester": self.semester,
            "courses": json.loads(self.courses_json),
            "total_sks": self.total_sks,
            "status": self.status,
            "submitted_at": self.submitted_at.isoformat() if self.submitted_at else None,
        }
