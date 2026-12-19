from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.schemas.cash import (
    CashMovementCreateRequest,
    CashRegisterCreateRequest,
    CashSessionCloseRequest,
    CashSessionOpenRequest,
)


def test_cash_session_open_accepts_exact_decimal_string() -> None:
    request = CashSessionOpenRequest(
        register_id="11111111-1111-4111-8111-111111111115",
        opening_amount="1500.50",
    )

    assert request.opening_amount == Decimal("1500.50")


def test_cash_session_open_rejects_float() -> None:
    with pytest.raises(ValidationError, match="decimal string"):
        CashSessionOpenRequest(
            register_id="11111111-1111-4111-8111-111111111115",
            opening_amount=1500.5,
        )


def test_cash_movement_restricts_movement_types() -> None:
    with pytest.raises(ValidationError, match="Unsupported cash movement type"):
        CashMovementCreateRequest(
            movement_type="correction",
            amount="10.00",
            reason="Not a supported movement",
        )


def test_cash_movement_requires_reason() -> None:
    with pytest.raises(ValidationError):
        CashMovementCreateRequest(
            movement_type="cash_in",
            amount="10.00",
            reason=" ",
        )


def test_cash_close_accepts_exact_decimal_string() -> None:
    request = CashSessionCloseRequest(counted_closing_amount="1200.00")

    assert request.counted_closing_amount == Decimal("1200.00")


def test_cash_register_trims_code_and_name() -> None:
    request = CashRegisterCreateRequest(
        branch_id="11111111-1111-4111-8111-111111111112",
        code=" REG-01 ",
        name=" Main register ",
    )

    assert request.code == "REG-01"
    assert request.name == "Main register"

def test_tiny_cash_movement_that_rounds_to_zero_is_rejected() -> None:
    with pytest.raises(ValidationError, match="greater than zero after currency rounding"):
        CashMovementCreateRequest(
            movement_type="cash_in",
            amount="0.004",
            reason="Too small",
        )
