from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.schemas.accounting import (
    AccountingAccountCreateRequest,
    AccountingMappingUpdateRequest,
    AccountingPeriodCreateRequest,
    TaxRuleCreateRequest,
)


def test_chart_account_requires_supported_class_and_trims_values() -> None:
    account = AccountingAccountCreateRequest(
        account_code=" 7000 ",
        account_name=" Sales revenue ",
        account_class="income",
    )
    assert account.account_code == "7000"
    assert account.account_name == "Sales revenue"

    with pytest.raises(ValidationError, match="Unsupported account class"):
        AccountingAccountCreateRequest(
            account_code="X",
            account_name="Invalid account",
            account_class="cash",
        )


def test_mapping_accepts_explicit_account_ids() -> None:
    mapping = AccountingMappingUpdateRequest(
        cash_account_id="11111111-1111-4111-8111-111111112001",
        bank_transfer_account_id="11111111-1111-4111-8111-111111112002",
        tpe_clearing_account_id="11111111-1111-4111-8111-111111112003",
        sales_revenue_account_id="11111111-1111-4111-8111-111111112004",
        output_tax_account_id="11111111-1111-4111-8111-111111112005",
        inventory_account_id="11111111-1111-4111-8111-111111112006",
        cost_of_goods_sold_account_id="11111111-1111-4111-8111-111111112007",
    )
    assert mapping.sales_revenue_account_id is not None


def test_tax_rule_accepts_exact_rate_string() -> None:
    tax = TaxRuleCreateRequest(
        code="VAT19",
        label="VAT 19%",
        rate="0.190000",
        valid_from=date(2027, 1, 1),
    )
    assert tax.rate == Decimal("0.190000")


def test_tax_rule_rejects_float_rate() -> None:
    with pytest.raises(ValidationError, match="decimal strings"):
        TaxRuleCreateRequest(
            code="VAT19",
            label="VAT 19%",
            rate=0.19,
            valid_from=date(2027, 1, 1),
        )


def test_tax_rule_rejects_invalid_effective_date_range() -> None:
    with pytest.raises(ValidationError, match="end date cannot precede"):
        TaxRuleCreateRequest(
            code="VAT19",
            label="VAT 19%",
            rate="0.190000",
            valid_from=date(2027, 2, 1),
            valid_until=date(2027, 1, 1),
        )


def test_accounting_period_accepts_valid_range() -> None:
    period = AccountingPeriodCreateRequest(
        name="FY 2027",
        starts_on=date(2027, 1, 1),
        ends_on=date(2027, 12, 31),
    )
    assert period.name == "FY 2027"


def test_accounting_period_rejects_inverted_range() -> None:
    with pytest.raises(ValidationError, match="end date cannot precede"):
        AccountingPeriodCreateRequest(
            name="Invalid period",
            starts_on=date(2027, 12, 31),
            ends_on=date(2027, 1, 1),
        )
