from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.domain.money import money


class CashRegisterCreateRequest(BaseModel):
    branch_id: UUID
    code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=120)

    @field_validator("code", "name")
    @classmethod
    def trim_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("This field cannot be empty")
        return cleaned


class CashRegisterResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    branch_id: UUID
    code: str
    name: str
    is_active: bool
    created_at: datetime


class CashSessionOpenRequest(BaseModel):
    register_id: UUID
    opening_amount: Decimal = Field(ge=0)

    @field_validator("opening_amount", mode="before")
    @classmethod
    def reject_float(cls, value):
        if isinstance(value, float):
            raise ValueError("Send money as a decimal string")
        return value

    @field_validator("opening_amount")
    @classmethod
    def normalise_amount(cls, value: Decimal) -> Decimal:
        return money(value)


class CashMovementCreateRequest(BaseModel):
    movement_type: str
    amount: Decimal = Field(gt=0)
    reason: str = Field(min_length=2, max_length=300)
    reference: str | None = Field(default=None, max_length=120)

    @field_validator("amount", mode="before")
    @classmethod
    def reject_float(cls, value):
        if isinstance(value, float):
            raise ValueError("Send money as a decimal string")
        return value

    @field_validator("amount")
    @classmethod
    def normalise_amount(cls, value: Decimal) -> Decimal:
        rounded = money(value)
        if rounded <= 0:
            raise ValueError("Amount must remain greater than zero after currency rounding")
        return rounded

    @field_validator("reason")
    @classmethod
    def trim_reason(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Reason cannot be empty")
        return cleaned

    @field_validator("reference")
    @classmethod
    def trim_reference(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None

    @model_validator(mode="after")
    def validate_movement_type(self):
        allowed = {"cash_in", "cash_out", "float", "cash_drop"}
        if self.movement_type not in allowed:
            raise ValueError("Unsupported cash movement type")
        return self


class CashSessionCloseRequest(BaseModel):
    counted_closing_amount: Decimal = Field(ge=0)

    @field_validator("counted_closing_amount", mode="before")
    @classmethod
    def reject_float(cls, value):
        if isinstance(value, float):
            raise ValueError("Send money as a decimal string")
        return value

    @field_validator("counted_closing_amount")
    @classmethod
    def normalise_amount(cls, value: Decimal) -> Decimal:
        return money(value)


class CashSessionResponse(BaseModel):
    id: UUID
    register_id: UUID
    register_name: str
    status: str
    opening_amount: Decimal
    expected_closing_amount: Decimal
    counted_closing_amount: Decimal | None
    difference_amount: Decimal | None
    opened_at: datetime
    closed_at: datetime | None


class CashMovementResponse(BaseModel):
    id: UUID
    cash_session_id: UUID
    movement_type: str
    amount: Decimal
    reason: str
    reference: str | None
    created_at: datetime
