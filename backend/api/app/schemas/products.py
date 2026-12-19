from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.domain.money import money


class ProductCreateRequest(BaseModel):
    sku: str = Field(min_length=2, max_length=64)
    barcode: str | None = Field(default=None, max_length=100)
    name: str = Field(min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    unit_code: str = Field(default="unit", min_length=1, max_length=20)
    category_id: UUID | None = None
    tax_rule_id: UUID | None = None
    selling_price: Decimal = Field(ge=0)
    cost_price: Decimal | None = Field(default=None, ge=0)

    @field_validator("selling_price", "cost_price", mode="before")
    @classmethod
    def reject_binary_float(cls, value):
        if isinstance(value, float):
            raise ValueError(
                "Send monetary amounts as decimal strings, not "
                "JSON floating-point values"
            )
        return value

    @field_validator("selling_price")
    @classmethod
    def normalise_selling_price(cls, value: Decimal) -> Decimal:
        return money(value, field="selling_price")

    @field_validator("cost_price")
    @classmethod
    def normalise_cost_price(cls, value: Decimal | None) -> Decimal | None:
        return (
            value.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
            if value is not None
            else None
        )

    @field_validator("sku", "name", "unit_code")
    @classmethod
    def trim_required_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("This field cannot be empty")
        return cleaned

    @field_validator("barcode", "description")
    @classmethod
    def trim_optional_text(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None


class ProductUpdateRequest(BaseModel):
    sku: str | None = Field(default=None, min_length=2, max_length=64)
    barcode: str | None = Field(default=None, max_length=100)
    name: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    unit_code: str | None = Field(default=None, min_length=1, max_length=20)
    category_id: UUID | None = None
    tax_rule_id: UUID | None = None
    selling_price: Decimal | None = Field(default=None, ge=0)
    cost_price: Decimal | None = Field(default=None, ge=0)
    is_active: bool | None = None

    @field_validator("selling_price", "cost_price", mode="before")
    @classmethod
    def reject_binary_float(cls, value):
        if isinstance(value, float):
            raise ValueError(
                "Send monetary amounts as decimal strings, not "
                "JSON floating-point values"
            )
        return value

    @field_validator("selling_price")
    @classmethod
    def normalise_selling_price(cls, value: Decimal | None) -> Decimal:
        if value is None:
            raise ValueError("selling_price cannot be null")
        return money(value, field="selling_price")

    @field_validator("cost_price")
    @classmethod
    def normalise_cost_price(cls, value: Decimal | None) -> Decimal | None:
        return (
            value.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
            if value is not None
            else None
        )

    @model_validator(mode="after")
    def reject_null_for_non_nullable_fields(self):
        for field_name in ("sku", "name", "unit_code", "selling_price", "is_active"):
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"{field_name} cannot be null")
        return self


class ProductResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    sku: str
    barcode: str | None
    name: str
    description: str | None
    unit_code: str
    category_id: UUID | None
    tax_rule_id: UUID | None
    selling_price: Decimal
    cost_price: Decimal | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ProductListResponse(BaseModel):
    items: list[ProductResponse]
    page: int
    page_size: int
    total: int


class ProductPriceHistoryItem(BaseModel):
    id: UUID
    old_price: Decimal
    new_price: Decimal
    changed_by: UUID | None
    changed_at: datetime
    change_reason: str | None
