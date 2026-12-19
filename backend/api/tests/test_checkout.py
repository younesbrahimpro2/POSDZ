import pytest
from pydantic import ValidationError

from app.schemas.checkout import (
    SaleCheckoutLineRequest,
    SaleCheckoutPaymentRequest,
    SaleCheckoutRequest,
)


def test_checkout_line_accepts_exact_decimal_quantity() -> None:
    line = SaleCheckoutLineRequest(
        product_id="11111111-1111-4111-8111-111111111114",
        quantity="2.125",
        discount_amount="10.00",
    )

    assert str(line.quantity) == "2.125"
    assert str(line.discount_amount) == "10.00"


def test_checkout_line_rejects_binary_float() -> None:
    with pytest.raises(ValidationError, match="decimal strings"):
        SaleCheckoutLineRequest(
            product_id="11111111-1111-4111-8111-111111111114",
            quantity=1.5,
        )


def test_cash_payment_does_not_need_external_reference() -> None:
    payment = SaleCheckoutPaymentRequest(method="cash", amount="100.00")

    assert payment.method == "cash"
    assert payment.provider_transaction_reference is None


def test_transfer_payment_requires_reference() -> None:
    with pytest.raises(ValidationError, match="verified transfer or terminal reference"):
        SaleCheckoutPaymentRequest(method="bank_transfer", amount="100.00")


def test_tpe_payment_requires_terminal_and_transaction_references() -> None:
    with pytest.raises(ValidationError, match="TPE terminal reference"):
        SaleCheckoutPaymentRequest(
            method="tpe",
            amount="100.00",
            provider_transaction_reference="TX-001",
        )

    payment = SaleCheckoutPaymentRequest(
        method="tpe",
        amount="100.00",
        terminal_reference="TPE-01",
        provider_transaction_reference="TX-001",
    )
    assert payment.terminal_reference == "TPE-01"


def test_checkout_requires_at_least_one_item_and_payment() -> None:
    with pytest.raises(ValidationError):
        SaleCheckoutRequest(
            cash_session_id="11111111-1111-4111-8111-111111111116",
            warehouse_id="11111111-1111-4111-8111-111111111117",
            items=[],
            payments=[],
        )
