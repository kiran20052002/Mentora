from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


FeeType = Literal["one_time", "installments"]
PaymentMethod = Literal["Cash", "UPI", "Bank Transfer", "Other"]
PaymentStatus = Literal["confirmed", "reversed"]
FeeStatus = Literal["unpaid", "partial", "paid"]


def _validate_amount(value: float) -> float:
    if round(value, 2) != value:
        raise ValueError("Amount may have at most two decimal places.")
    return value


class InstallmentRequest(BaseModel):
    due_date: date
    amount: float = Field(..., gt=0, le=1_000_000_000)

    _amount_precision = field_validator("amount")(_validate_amount)


class InstallmentRecord(InstallmentRequest):
    id: str


class FeeRecord(BaseModel):
    id: str
    organization_id: str
    student_id: str
    title: str
    fee_type: FeeType
    amount: float
    installments: list[InstallmentRecord]
    total_paid: float = 0
    created_by: str
    created_at: datetime


class InstallmentPublic(InstallmentRecord):
    paid_amount: float
    outstanding_amount: float
    status: FeeStatus


class FeePublic(FeeRecord):
    model_config = ConfigDict(from_attributes=True)

    student_name: str
    outstanding_amount: float
    status: FeeStatus
    installments: list[InstallmentPublic]


class FeeCreateRequest(BaseModel):
    student_id: str
    title: str = Field(..., min_length=1, max_length=120)
    fee_type: FeeType
    amount: float = Field(..., gt=0, le=1_000_000_000)
    installments: list[InstallmentRequest] = Field(default_factory=list, max_length=60)

    _amount_precision = field_validator("amount")(_validate_amount)

    @field_validator("title")
    @classmethod
    def strip_title(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Fee title cannot be empty.")
        return stripped

    @model_validator(mode="after")
    def validate_schedule(self) -> "FeeCreateRequest":
        if self.fee_type == "one_time":
            if self.installments:
                raise ValueError("One-time fees cannot include an installment schedule.")
        elif not self.installments:
            raise ValueError("Installment-based fees require at least one installment.")
        elif round(sum(item.amount for item in self.installments), 2) != self.amount:
            raise ValueError("Installment amounts must add up to the fee amount.")
        return self


class PaymentRecord(BaseModel):
    id: str
    organization_id: str
    fee_id: str
    student_id: str
    amount: float
    method: PaymentMethod
    payment_date: date
    notes: str | None = None
    installment_id: str | None = None
    receipt_number: str
    record_type: Literal["payment", "reversal"] = "payment"
    reverses_payment_id: str | None = None
    idempotency_key: str | None = None
    recorded_by: str
    created_at: datetime


class PaymentPublic(PaymentRecord):
    model_config = ConfigDict(from_attributes=True)

    student_name: str
    fee_title: str
    status: PaymentStatus
    reversed_by: str | None = None


class PaymentCreateRequest(BaseModel):
    amount: float = Field(..., gt=0, le=1_000_000_000)
    method: PaymentMethod
    payment_date: date
    installment_id: str | None = Field(default=None, min_length=1)
    notes: str | None = Field(default=None, max_length=500)
    idempotency_key: str = Field(..., min_length=1, max_length=120)

    _amount_precision = field_validator("amount")(_validate_amount)

    @field_validator("idempotency_key")
    @classmethod
    def strip_idempotency_key(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Idempotency key cannot be empty.")
        return stripped


class PaymentReversalRequest(BaseModel):
    reason: str = Field(..., min_length=1, max_length=500)

    @field_validator("reason")
    @classmethod
    def strip_reason(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Reversal reason cannot be empty.")
        return stripped


class FeeSummary(BaseModel):
    collected_revenue: float
    outstanding_fees: float
