from __future__ import annotations

from datetime import date
from typing import Any

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=1, max_length=128)


class GenerateBillingRequest(BaseModel):
    semester: str = Field(..., min_length=3, max_length=32, examples=["2026-2"])
    semester_name: str | None = Field(default=None, max_length=100)
    start_date: date | None = None
    due_days: int = Field(default=14, ge=1, le=90)


class ManualPaymentRequest(BaseModel):
    billing_id: int = Field(..., gt=0)
    amount: int = Field(..., gt=0)
    method: str = Field(..., min_length=1, max_length=100)
    notes: str | None = Field(default=None, max_length=500)


class WebhookPayload(BaseModel):
    transaction_id: str = Field(..., min_length=2, max_length=80)
    billing_id: int = Field(..., gt=0)
    amount: int = Field(..., gt=0)
    status: str = Field(..., min_length=2, max_length=32)
    payment_method: str | None = Field(default="Payment Gateway (VA)", max_length=100)
    signature: str | None = Field(default=None, max_length=256)


class SimulateGatewayRequest(BaseModel):
    billing_id: int = Field(..., gt=0)
    amount: int = Field(..., gt=0)
    payment_method: str = Field(default="Virtual Account BCA", max_length=100)
    status: str = Field(default="success", max_length=32)
    transaction_id: str | None = Field(default=None, max_length=80)


class PenaltyConfigRequest(BaseModel):
    penalty_mode: str = Field(..., pattern="^(percentage_per_month|fixed_per_month)$")
    penalty_rate_percent: float = Field(..., ge=0.0, le=50.0)
    penalty_fixed_amount: int = Field(..., ge=0, le=5_000_000)
    penalty_max_percent: float = Field(..., ge=0.0, le=100.0)


class SemesterConfigRequest(BaseModel):
    code: str = Field(..., min_length=3, max_length=32)
    name: str = Field(..., min_length=3, max_length=100)
    start_date: date
    due_days: int = Field(default=14, ge=1, le=90)
    is_current: bool = False


class KRSSubmitRequest(BaseModel):
    nim: str = Field(..., min_length=3, max_length=32)
    semester: str = Field(..., min_length=3, max_length=32)
    courses: list[dict[str, Any]] = Field(..., min_length=1)


class CsvReportRequest(BaseModel):
    csv_content: str = Field(..., min_length=1)
    reference_month: str | None = Field(default=None, description="Format YYYY-MM")
