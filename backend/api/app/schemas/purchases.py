from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

from app.domain.money import money, quantity


class SupplierCreateRequest(BaseModel):
    code: str = Field(min_length=2, max_length=40)
    legal_name: str = Field(min_length=2, max_length=200)
    phone: str | None = Field(default=None, max_length=40)
    email: str | None = Field(default=None, max_length=254)
    tax_identifier: str | None = Field(default=None, max_length=80)

    @field_validator("code")
    @classmethod
    def normalise_code(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if not cleaned:
            raise ValueError("Supplier code cannot be empty")
        return cleaned

    @field_validator("legal_name")
    @classmethod
    def trim_legal_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Supplier legal name cannot be empty")
        return cleaned

    @field_validator("phone", "email", "tax_identifier")
    @classmethod
    def trim_optional_text(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None


class SupplierUpdateRequest(BaseModel):
    legal_name: str | None = Field(default=None, min_length=2, max_length=200)
    phone: str | None = Field(default=None, max_length=40)
    email: str | None = Field(default=None, max_length=254)
    tax_identifier: str | None = Field(default=None, max_length=80)
    is_active: bool | None = None

    @field_validator("legal_name")
    @classmethod
    def trim_legal_name(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("Supplier legal name cannot be null")
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Supplier legal name cannot be empty")
        return cleaned

    @field_validator("phone", "email", "tax_identifier")
    @classmethod
    def trim_optional_text(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None

    @model_validator(mode="after")
    def require_a_change(self):
        if not self.model_fields_set:
            raise ValueError("At least one supplier field must be provided")
        return self


class SupplierResponse(BaseModel):
    id: UUID
    code: str
    legal_name: str
    phone: str | None
    email: str | None
    tax_identifier: str | None
    is_active: bool
    created_at: datetime


class PurchaseLineCreateRequest(BaseModel):
    product_id: UUID
    quantity_ordered: Decimal = Field(gt=0)
    unit_cost: Decimal = Field(gt=0)
    tax_amount: Decimal = Field(default=Decimal("0"), ge=0)

    @field_validator("quantity_ordered", "unit_cost", "tax_amount", mode="before")
    @classmethod
    def reject_float_values(cls, value):
        if isinstance(value, float):
            raise ValueError("Send purchase quantities and amounts as decimal strings")
        return value

    @field_validator("quantity_ordered")
    @classmethod
    def normalise_quantity(cls, value: Decimal) -> Decimal:
        amount = quantity(value)
        if amount <= 0:
            raise ValueError("Purchase quantity must remain greater than zero after rounding")
        return amount

    @field_validator("unit_cost")
    @classmethod
    def normalise_unit_cost(cls, value: Decimal) -> Decimal:
        amount = value.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
        if amount <= 0:
            raise ValueError("Purchase unit cost must remain greater than zero")
        return amount

    @field_validator("tax_amount")
    @classmethod
    def normalise_tax_amount(cls, value: Decimal) -> Decimal:
        return money(value, field="purchase tax amount")


class PurchaseCreateRequest(BaseModel):
    branch_id: UUID
    supplier_id: UUID
    document_number: str | None = Field(default=None, max_length=120)
    items: list[PurchaseLineCreateRequest] = Field(min_length=1, max_length=100)

    @field_validator("document_number")
    @classmethod
    def trim_document_number(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None

    @model_validator(mode="after")
    def validate_unique_products(self):
        product_ids = [line.product_id for line in self.items]
        if len(product_ids) != len(set(product_ids)):
            raise ValueError("A product may only appear once in a purchase order")
        return self


class PurchaseItemResponse(BaseModel):
    id: UUID
    product_id: UUID
    sku: str
    product_name: str
    quantity_ordered: Decimal
    quantity_received: Decimal
    unit_cost: Decimal
    tax_amount: Decimal


class PurchaseResponse(BaseModel):
    id: UUID
    branch_id: UUID
    supplier_id: UUID
    supplier_name: str
    document_number: str | None
    status: str
    currency_code: str
    subtotal: Decimal
    tax_total: Decimal
    total_amount: Decimal
    created_at: datetime
    received_at: datetime | None
    items: list[PurchaseItemResponse]


class PurchaseSummaryResponse(BaseModel):
    id: UUID
    branch_id: UUID
    supplier_id: UUID
    supplier_name: str
    document_number: str | None
    status: str
    currency_code: str
    subtotal: Decimal
    tax_total: Decimal
    total_amount: Decimal
    created_at: datetime
    received_at: datetime | None
    item_count: int


class PurchaseReceiveLineRequest(BaseModel):
    purchase_item_id: UUID
    quantity_received: Decimal = Field(gt=0)

    @field_validator("quantity_received", mode="before")
    @classmethod
    def reject_float_quantity(cls, value):
        if isinstance(value, float):
            raise ValueError("Send received quantities as decimal strings")
        return value

    @field_validator("quantity_received")
    @classmethod
    def normalise_quantity(cls, value: Decimal) -> Decimal:
        amount = quantity(value)
        if amount <= 0:
            raise ValueError("Received quantity must remain greater than zero after rounding")
        return amount


class PurchaseReceiveRequest(BaseModel):
    warehouse_id: UUID
    supplier_delivery_note: str | None = Field(default=None, max_length=120)
    items: list[PurchaseReceiveLineRequest] = Field(min_length=1, max_length=100)

    @field_validator("supplier_delivery_note")
    @classmethod
    def trim_delivery_note(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None

    @model_validator(mode="after")
    def validate_unique_purchase_items(self):
        item_ids = [line.purchase_item_id for line in self.items]
        if len(item_ids) != len(set(item_ids)):
            raise ValueError("A purchase item may only be received once per receipt")
        return self


class PurchaseReceiptItemResponse(BaseModel):
    id: UUID
    purchase_item_id: UUID
    product_id: UUID
    product_name: str
    quantity_received: Decimal
    unit_cost: Decimal
    subtotal: Decimal
    tax_amount: Decimal
    total_amount: Decimal


class PurchaseReceiptResponse(BaseModel):
    id: UUID
    purchase_id: UUID
    receipt_number: str
    warehouse_id: UUID
    journal_entry_id: UUID
    supplier_delivery_note: str | None
    subtotal: Decimal
    tax_total: Decimal
    total_amount: Decimal
    created_at: datetime
    items: list[PurchaseReceiptItemResponse]
