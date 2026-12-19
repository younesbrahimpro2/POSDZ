from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

from app.domain.money import quantity


class SupplierReturnLineCreate(BaseModel):
    receipt_item_id: UUID
    quantity_returned: Decimal = Field(gt=0)

    @field_validator("quantity_returned", mode="before")
    @classmethod
    def reject_float_quantity(cls, value):
        if isinstance(value, float):
            raise ValueError("Send supplier return quantities as decimal strings")
        return value

    @field_validator("quantity_returned")
    @classmethod
    def normalise_quantity(cls, value: Decimal) -> Decimal:
        amount = quantity(value)
        if amount <= 0:
            raise ValueError("Return quantity must remain greater than zero")
        return amount


class SupplierReturnCreateRequest(BaseModel):
    receipt_id: UUID
    supplier_credit_note: str | None = Field(default=None, max_length=120)
    reason: str = Field(min_length=3, max_length=300)
    items: list[SupplierReturnLineCreate] = Field(min_length=1, max_length=100)

    @field_validator("supplier_credit_note")
    @classmethod
    def trim_credit_note(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None

    @field_validator("reason")
    @classmethod
    def trim_reason(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 3:
            raise ValueError("A return reason is required")
        return cleaned

    @model_validator(mode="after")
    def validate_unique_receipt_items(self):
        item_ids = [line.receipt_item_id for line in self.items]
        if len(item_ids) != len(set(item_ids)):
            raise ValueError("A receipt item may only appear once per supplier return")
        return self


class SupplierReturnItemResponse(BaseModel):
    id: UUID
    receipt_item_id: UUID
    product_id: UUID
    product_name: str
    quantity_returned: Decimal
    unit_cost: Decimal
    subtotal: Decimal
    tax_amount: Decimal
    total_amount: Decimal


class SupplierReturnResponse(BaseModel):
    id: UUID
    supplier_id: UUID
    purchase_id: UUID
    receipt_id: UUID
    return_reference: str
    supplier_credit_note: str | None
    reason: str
    branch_id: UUID
    warehouse_id: UUID
    journal_entry_id: UUID
    subtotal: Decimal
    tax_total: Decimal
    total_amount: Decimal
    returned_at: datetime
    items: list[SupplierReturnItemResponse]


class SupplierReturnSummaryResponse(BaseModel):
    id: UUID
    receipt_id: UUID
    return_reference: str
    supplier_credit_note: str | None
    reason: str
    total_amount: Decimal
    returned_at: datetime
    item_count: int
