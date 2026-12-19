from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.domain.money import money, quantity


class SaleCheckoutLineRequest(BaseModel):
    product_id: UUID
    quantity: Decimal = Field(gt=0)
    discount_amount: Decimal = Field(default=Decimal("0"), ge=0)

    @field_validator("quantity", "discount_amount", mode="before")
    @classmethod
    def reject_float_values(cls, value):
        if isinstance(value, float):
            raise ValueError("Send quantities and money as decimal strings")
        return value

    @field_validator("quantity")
    @classmethod
    def normalise_quantity(cls, value: Decimal) -> Decimal:
        amount = quantity(value)
        if amount <= 0:
            raise ValueError("Quantity must remain greater than zero after rounding")
        return amount

    @field_validator("discount_amount")
    @classmethod
    def normalise_discount(cls, value: Decimal) -> Decimal:
        return money(value, field="discount_amount")


class SaleCheckoutPaymentRequest(BaseModel):
    method: Literal["cash", "bank_transfer", "tpe"]
    amount: Decimal = Field(gt=0)
    provider_name: str | None = Field(default=None, max_length=120)
    terminal_reference: str | None = Field(default=None, max_length=120)
    provider_transaction_reference: str | None = Field(default=None, max_length=160)

    @field_validator("amount", mode="before")
    @classmethod
    def reject_float_amount(cls, value):
        if isinstance(value, float):
            raise ValueError("Send payment amounts as decimal strings")
        return value

    @field_validator("amount")
    @classmethod
    def normalise_amount(cls, value: Decimal) -> Decimal:
        amount = money(value, field="payment amount")
        if amount <= 0:
            raise ValueError("Payment amount must remain greater than zero after rounding")
        return amount

    @field_validator("provider_name", "terminal_reference", "provider_transaction_reference")
    @classmethod
    def trim_optional_fields(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None

    @field_validator("provider_transaction_reference")
    @classmethod
    def require_manual_external_reference(cls, value: str | None, info):
        if info.data.get("method") in {"bank_transfer", "tpe"} and not value:
            raise ValueError("A verified transfer or terminal reference is required")
        return value

    @field_validator("terminal_reference")
    @classmethod
    def require_terminal_reference(cls, value: str | None, info):
        if info.data.get("method") == "tpe" and not value:
            raise ValueError("A TPE terminal reference is required")
        return value


class SaleCheckoutRequest(BaseModel):
    cash_session_id: UUID
    warehouse_id: UUID
    items: list[SaleCheckoutLineRequest] = Field(min_length=1, max_length=100)
    payments: list[SaleCheckoutPaymentRequest] = Field(min_length=1, max_length=10)


class SaleCheckoutLineResponse(BaseModel):
    id: UUID
    product_id: UUID
    sku: str
    name: str
    quantity: Decimal
    unit_price: Decimal
    discount_amount: Decimal
    tax_rate: Decimal
    tax_amount: Decimal
    unit_cost: Decimal
    line_total: Decimal


class SaleCheckoutPaymentResponse(BaseModel):
    id: UUID
    method: str
    state: str
    amount: Decimal
    provider_name: str | None
    terminal_reference: str | None
    provider_transaction_reference: str | None


class SaleCheckoutResponse(BaseModel):
    id: UUID
    receipt_number: str
    branch_id: UUID
    cash_session_id: UUID
    warehouse_id: UUID
    status: str
    currency_code: str
    subtotal: Decimal
    discount_total: Decimal
    tax_total: Decimal
    total_amount: Decimal
    total_cost: Decimal
    journal_entry_id: UUID
    journal_entry_number: str
    created_at: datetime
    completed_at: datetime
    items: list[SaleCheckoutLineResponse]
    payments: list[SaleCheckoutPaymentResponse]
