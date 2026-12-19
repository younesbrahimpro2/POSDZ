from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

from app.domain.money import quantity


class StockTransferLineCreate(BaseModel):
    product_id: UUID
    quantity: Decimal = Field(gt=0)

    @field_validator("quantity", mode="before")
    @classmethod
    def reject_float_quantity(cls, value):
        if isinstance(value, float):
            raise ValueError("Send transfer quantities as decimal strings")
        return value

    @field_validator("quantity")
    @classmethod
    def normalise_quantity(cls, value: Decimal) -> Decimal:
        amount = quantity(value)
        if amount <= 0:
            raise ValueError("Transfer quantity must remain greater than zero")
        return amount


class StockTransferCreateRequest(BaseModel):
    source_warehouse_id: UUID
    destination_warehouse_id: UUID
    note: str | None = Field(default=None, max_length=300)
    items: list[StockTransferLineCreate] = Field(min_length=1, max_length=100)

    @field_validator("note")
    @classmethod
    def trim_note(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None

    @model_validator(mode="after")
    def validate_transfer(self):
        if self.source_warehouse_id == self.destination_warehouse_id:
            raise ValueError("Source and destination warehouses must be different")
        product_ids = [line.product_id for line in self.items]
        if len(product_ids) != len(set(product_ids)):
            raise ValueError("A product may only appear once in a stock transfer")
        return self


class StockTransferItemResponse(BaseModel):
    id: UUID
    product_id: UUID
    sku: str
    product_name: str
    unit_code: str
    quantity: Decimal
    unit_cost: Decimal
    source_balance_after: Decimal
    destination_balance_after: Decimal


class StockTransferResponse(BaseModel):
    id: UUID
    transfer_reference: str
    source_branch_id: UUID
    source_branch_code: str
    source_branch_name: str
    destination_branch_id: UUID
    destination_branch_code: str
    destination_branch_name: str
    source_warehouse_id: UUID
    source_warehouse_code: str
    source_warehouse_name: str
    destination_warehouse_id: UUID
    destination_warehouse_code: str
    destination_warehouse_name: str
    status: str
    note: str | None
    created_by: UUID
    completed_at: datetime
    items: list[StockTransferItemResponse]


class StockTransferSummaryResponse(BaseModel):
    id: UUID
    transfer_reference: str
    source_branch_code: str
    source_branch_name: str
    destination_branch_code: str
    destination_branch_name: str
    source_warehouse_code: str
    source_warehouse_name: str
    destination_warehouse_code: str
    destination_warehouse_name: str
    status: str
    note: str | None
    completed_at: datetime
    item_count: int
