from datetime import datetime
from decimal import Decimal
from uuid import UUID

from decimal import ROUND_HALF_UP

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.domain.money import quantity


class WarehouseCreateRequest(BaseModel):
    branch_id: UUID
    code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=160)

    @field_validator("code", "name")
    @classmethod
    def trim_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("This field cannot be empty")
        return cleaned


class WarehouseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    branch_id: UUID
    code: str
    name: str
    is_active: bool
    created_at: datetime


class InventoryAdjustmentRequest(BaseModel):
    product_id: UUID
    warehouse_id: UUID
    quantity_delta: Decimal
    unit_cost: Decimal | None = Field(default=None, ge=0)
    reason: str = Field(min_length=2, max_length=300)

    @field_validator("quantity_delta", "unit_cost", mode="before")
    @classmethod
    def reject_float_values(cls, value):
        if isinstance(value, float):
            raise ValueError("Send quantities and costs as decimal strings")
        return value

    @field_validator("quantity_delta")
    @classmethod
    def normalise_quantity_delta(cls, value: Decimal) -> Decimal:
        amount = quantity(value)
        if amount == 0:
            raise ValueError("Quantity adjustment must not round to zero")
        return amount

    @field_validator("unit_cost")
    @classmethod
    def normalise_unit_cost(cls, value: Decimal | None) -> Decimal | None:
        if value is None:
            return None
        return value.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)

    @field_validator("reason")
    @classmethod
    def trim_reason(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Reason cannot be empty")
        return cleaned


class InventoryBalanceResponse(BaseModel):
    organization_id: UUID
    warehouse_id: UUID
    warehouse_code: str
    warehouse_name: str
    product_id: UUID
    sku: str
    barcode: str | None
    product_name: str
    unit_code: str
    quantity_on_hand: Decimal


class InventoryMovementResponse(BaseModel):
    id: UUID
    product_id: UUID
    warehouse_id: UUID
    movement_type: str
    quantity_delta: Decimal
    unit_cost: Decimal | None
    source_type: str
    source_id: UUID
    reason: str | None
    occurred_at: datetime
    balance_before: Decimal | None = None
    balance_after: Decimal | None = None
