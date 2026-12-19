from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class AccountingAccountCreateRequest(BaseModel):
    account_code: str = Field(min_length=1, max_length=40)
    account_name: str = Field(min_length=2, max_length=180)
    account_class: str
    parent_id: UUID | None = None
    is_postable: bool = True

    @field_validator("account_code", "account_name")
    @classmethod
    def trim_required_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("This field cannot be empty")
        return cleaned

    @field_validator("account_class")
    @classmethod
    def validate_account_class(cls, value: str) -> str:
        allowed = {"asset", "liability", "equity", "income", "expense"}
        if value not in allowed:
            raise ValueError("Unsupported account class")
        return value


class AccountingAccountUpdateRequest(BaseModel):
    account_name: str | None = Field(default=None, min_length=2, max_length=180)
    is_active: bool | None = None

    @field_validator("account_name")
    @classmethod
    def trim_account_name(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None


class AccountingAccountResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    parent_id: UUID | None
    account_code: str
    account_name: str
    account_class: str
    is_postable: bool
    is_active: bool
    created_at: datetime


class AccountingMappingUpdateRequest(BaseModel):
    cash_account_id: UUID
    bank_transfer_account_id: UUID
    tpe_clearing_account_id: UUID
    sales_revenue_account_id: UUID
    output_tax_account_id: UUID | None = None
    inventory_account_id: UUID
    cost_of_goods_sold_account_id: UUID
    accounts_payable_account_id: UUID | None = None
    input_tax_account_id: UUID | None = None


class AccountingMappingResponse(BaseModel):
    id: UUID
    cash_account_id: UUID
    bank_transfer_account_id: UUID
    tpe_clearing_account_id: UUID
    sales_revenue_account_id: UUID
    output_tax_account_id: UUID | None
    inventory_account_id: UUID
    cost_of_goods_sold_account_id: UUID
    accounts_payable_account_id: UUID | None
    input_tax_account_id: UUID | None
    updated_at: datetime


class TaxRuleCreateRequest(BaseModel):
    code: str = Field(min_length=1, max_length=40)
    label: str = Field(min_length=2, max_length=160)
    rate: Decimal = Field(ge=0, le=1)
    valid_from: date
    valid_until: date | None = None

    @field_validator("rate", mode="before")
    @classmethod
    def reject_float_rate(cls, value):
        if isinstance(value, float):
            raise ValueError("Tax rates must be provided as decimal strings")
        return value

    @field_validator("rate")
    @classmethod
    def normalise_rate(cls, value: Decimal) -> Decimal:
        return value.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)

    @field_validator("code", "label")
    @classmethod
    def trim_required_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("This field cannot be empty")
        return cleaned

    @model_validator(mode="after")
    def validate_date_range(self):
        if self.valid_until is not None and self.valid_until < self.valid_from:
            raise ValueError("Tax rule end date cannot precede its start date")
        return self


class TaxRuleResponse(BaseModel):
    id: UUID
    code: str
    label: str
    rate: Decimal
    valid_from: date
    valid_until: date | None
    is_active: bool


class AccountingPeriodCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    starts_on: date
    ends_on: date

    @field_validator("name")
    @classmethod
    def trim_period_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Period name cannot be empty")
        return cleaned

    @model_validator(mode="after")
    def validate_period_range(self):
        if self.ends_on < self.starts_on:
            raise ValueError("Accounting period end date cannot precede its start date")
        return self


class AccountingPeriodResponse(BaseModel):
    id: UUID
    name: str
    starts_on: date
    ends_on: date
    status: str
    created_at: datetime
