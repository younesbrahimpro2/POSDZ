from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

from app.domain.money import money


class SupplierPaymentAllocationCreate(BaseModel):
    receipt_id: UUID
    amount: Decimal = Field(gt=0)

    @field_validator("amount", mode="before")
    @classmethod
    def reject_float_amount(cls, value):
        if isinstance(value, float):
            raise ValueError("Send payment allocations as decimal strings")
        return value

    @field_validator("amount")
    @classmethod
    def normalise_amount(cls, value: Decimal) -> Decimal:
        amount = money(value, field="allocation amount")
        if amount <= 0:
            raise ValueError("Allocation must remain greater than zero")
        return amount


class SupplierPaymentCreateRequest(BaseModel):
    branch_id: UUID
    payment_method: Literal["cash", "bank_transfer"]
    amount: Decimal = Field(gt=0)
    cash_session_id: UUID | None = None
    reference: str | None = Field(default=None, max_length=120)
    allocations: list[SupplierPaymentAllocationCreate] = Field(min_length=1, max_length=100)

    @field_validator("amount", mode="before")
    @classmethod
    def reject_float_amount(cls, value):
        if isinstance(value, float):
            raise ValueError("Send payment amounts as decimal strings")
        return value

    @field_validator("amount")
    @classmethod
    def normalise_amount(cls, value: Decimal) -> Decimal:
        amount = money(value, field="supplier payment amount")
        if amount <= 0:
            raise ValueError("Payment must remain greater than zero")
        return amount

    @field_validator("reference")
    @classmethod
    def trim_reference(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None

    @model_validator(mode="after")
    def validate_payment_method_and_allocations(self):
        if self.payment_method == "cash":
            if self.cash_session_id is None:
                raise ValueError("A cash payment requires an open cash session")
        elif self.cash_session_id is not None:
            raise ValueError("Bank transfers must not use a cash session")
        elif not self.reference:
            raise ValueError("A bank transfer reference is required")

        receipt_ids = [line.receipt_id for line in self.allocations]
        if len(receipt_ids) != len(set(receipt_ids)):
            raise ValueError("A receipt may only appear once in a payment allocation")

        allocated = money(
            sum((line.amount for line in self.allocations), Decimal("0")),
            field="allocated amount",
        )
        if allocated != self.amount:
            raise ValueError("Payment amount must equal the sum of receipt allocations")
        return self


class SupplierPaymentAllocationResponse(BaseModel):
    receipt_id: UUID
    receipt_number: str
    amount: Decimal


class SupplierPaymentResponse(BaseModel):
    id: UUID
    supplier_id: UUID
    branch_id: UUID
    payment_method: str
    cash_session_id: UUID | None
    cash_movement_id: UUID | None
    reference: str | None
    amount: Decimal
    currency_code: str
    journal_entry_id: UUID
    paid_at: datetime
    allocations: list[SupplierPaymentAllocationResponse]


class SupplierStatementReceipt(BaseModel):
    receipt_id: UUID
    receipt_number: str
    purchase_id: UUID
    branch_id: UUID
    warehouse_id: UUID
    total_amount: Decimal
    returned_amount: Decimal
    paid_amount: Decimal
    outstanding_amount: Decimal
    created_at: datetime


class SupplierStatementReturn(BaseModel):
    id: UUID
    receipt_id: UUID
    receipt_number: str
    return_reference: str
    supplier_credit_note: str | None
    reason: str
    total_amount: Decimal
    returned_at: datetime


class SupplierStatementPayment(BaseModel):
    id: UUID
    branch_id: UUID
    payment_method: str
    reference: str | None
    amount: Decimal
    journal_entry_id: UUID
    paid_at: datetime


class SupplierStatementResponse(BaseModel):
    supplier_id: UUID
    code: str
    legal_name: str
    total_receipts: Decimal
    total_returns: Decimal
    total_paid: Decimal
    outstanding_amount: Decimal
    receipts: list[SupplierStatementReceipt]
    returns: list[SupplierStatementReturn]
    payments: list[SupplierStatementPayment]
