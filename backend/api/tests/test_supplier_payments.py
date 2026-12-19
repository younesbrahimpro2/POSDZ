from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.schemas.supplier_payments import SupplierPaymentCreateRequest

BRANCH_ID = "11111111-1111-4111-8111-111111111112"
SESSION_ID = "11111111-1111-4111-8111-111111111113"
RECEIPT_A = "11111111-1111-4111-8111-111111111116"
RECEIPT_B = "11111111-1111-4111-8111-111111111117"


def test_bank_transfer_payment_allocates_exactly_across_multiple_receipts() -> None:
    payment = SupplierPaymentCreateRequest(
        branch_id=BRANCH_ID,
        payment_method="bank_transfer",
        reference="  BANK-REF-001  ",
        amount="125.75",
        allocations=[
            {"receipt_id": RECEIPT_A, "amount": "100.00"},
            {"receipt_id": RECEIPT_B, "amount": "25.75"},
        ],
    )

    assert payment.reference == "BANK-REF-001"
    assert payment.amount == Decimal("125.75")
    assert sum((line.amount for line in payment.allocations), Decimal("0")) == payment.amount
    assert payment.cash_session_id is None


def test_cash_payment_requires_cash_session() -> None:
    with pytest.raises(ValidationError, match="requires an open cash session"):
        SupplierPaymentCreateRequest(
            branch_id=BRANCH_ID,
            payment_method="cash",
            amount="10.00",
            allocations=[{"receipt_id": RECEIPT_A, "amount": "10.00"}],
        )


def test_bank_transfer_requires_manual_reference() -> None:
    with pytest.raises(ValidationError, match="reference is required"):
        SupplierPaymentCreateRequest(
            branch_id=BRANCH_ID,
            payment_method="bank_transfer",
            amount="10.00",
            allocations=[{"receipt_id": RECEIPT_A, "amount": "10.00"}],
        )


def test_bank_transfer_cannot_use_cash_session() -> None:
    with pytest.raises(ValidationError, match="must not use a cash session"):
        SupplierPaymentCreateRequest(
            branch_id=BRANCH_ID,
            payment_method="bank_transfer",
            cash_session_id=SESSION_ID,
            reference="BANK-REF",
            amount="10.00",
            allocations=[{"receipt_id": RECEIPT_A, "amount": "10.00"}],
        )


def test_cash_payment_accepts_open_session_and_exact_allocations() -> None:
    payment = SupplierPaymentCreateRequest(
        branch_id=BRANCH_ID,
        payment_method="cash",
        cash_session_id=SESSION_ID,
        amount="10.00",
        allocations=[{"receipt_id": RECEIPT_A, "amount": "10.00"}],
    )

    assert payment.payment_method == "cash"
    assert payment.cash_session_id is not None


def test_payment_amount_must_equal_allocations() -> None:
    with pytest.raises(ValidationError, match="must equal the sum"):
        SupplierPaymentCreateRequest(
            branch_id=BRANCH_ID,
            payment_method="bank_transfer",
            reference="BANK-REF",
            amount="10.00",
            allocations=[{"receipt_id": RECEIPT_A, "amount": "9.99"}],
        )


def test_payment_rejects_duplicate_receipts() -> None:
    with pytest.raises(ValidationError, match="once in a payment"):
        SupplierPaymentCreateRequest(
            branch_id=BRANCH_ID,
            payment_method="bank_transfer",
            reference="BANK-REF",
            amount="20.00",
            allocations=[
                {"receipt_id": RECEIPT_A, "amount": "10.00"},
                {"receipt_id": RECEIPT_A, "amount": "10.00"},
            ],
        )


def test_payment_rejects_binary_float_values() -> None:
    with pytest.raises(ValidationError, match="decimal strings"):
        SupplierPaymentCreateRequest(
            branch_id=BRANCH_ID,
            payment_method="bank_transfer",
            reference="BANK-REF",
            amount=10.00,
            allocations=[{"receipt_id": RECEIPT_A, "amount": "10.00"}],
        )


def test_supplier_credit_balance_limits_future_payments_across_receipts() -> None:
    from app.api.routes.supplier_payments import _supplier_total_outstanding

    assert _supplier_total_outstanding(
        Decimal("250.00"),
        Decimal("75.00"),
        Decimal("100.00"),
    ) == Decimal("75.00")


def test_supplier_credit_after_paid_invoice_blocks_new_payment() -> None:
    from app.api.routes.supplier_payments import _supplier_total_outstanding

    assert _supplier_total_outstanding(
        Decimal("100.00"),
        Decimal("20.00"),
        Decimal("100.00"),
    ) == Decimal("-20.00")
