from decimal import Decimal

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.api.routes.supplier_returns import _calculate_supplier_return_totals
from app.schemas.supplier_returns import SupplierReturnCreateRequest, SupplierReturnLineCreate


RECEIPT = "11111111-1111-4111-8111-111111115006"
ITEM_A = "11111111-1111-4111-8111-111111115007"
ITEM_B = "11111111-1111-4111-8111-111111115008"


def test_supplier_return_accepts_fractional_quantity_and_trimmed_reason() -> None:
    request = SupplierReturnCreateRequest(
        receipt_id=RECEIPT,
        supplier_credit_note="  CN-2026-001 ",
        reason="  Damaged packaging  ",
        items=[{"receipt_item_id": ITEM_A, "quantity_returned": "0.250"}],
    )

    assert request.supplier_credit_note == "CN-2026-001"
    assert request.reason == "Damaged packaging"
    assert request.items[0].quantity_returned == Decimal("0.250")


def test_supplier_return_rejects_binary_float_quantity() -> None:
    with pytest.raises(ValidationError, match="decimal strings"):
        SupplierReturnLineCreate(
            receipt_item_id=ITEM_A,
            quantity_returned=0.25,
        )


def test_supplier_return_rejects_duplicate_receipt_item_lines() -> None:
    with pytest.raises(ValidationError, match="only appear once"):
        SupplierReturnCreateRequest(
            receipt_id=RECEIPT,
            reason="Damaged products",
            items=[
                {"receipt_item_id": ITEM_A, "quantity_returned": "1"},
                {"receipt_item_id": ITEM_A, "quantity_returned": "1"},
            ],
        )


def test_supplier_return_requires_meaningful_reason() -> None:
    with pytest.raises(ValidationError, match="return reason"):
        SupplierReturnCreateRequest(
            receipt_id=RECEIPT,
            reason="  ",
            items=[{"receipt_item_id": ITEM_A, "quantity_returned": "1"}],
        )


def test_supplier_return_tax_allocates_proportionally() -> None:
    subtotal, tax = _calculate_supplier_return_totals(
        Decimal("3.000"),
        Decimal("30.02"),
        Decimal("1.00"),
        Decimal("0.000"),
        Decimal("0.00"),
        Decimal("0.00"),
        Decimal("1.000"),
    )

    assert subtotal == Decimal("10.01")
    assert tax == Decimal("0.33")


def test_final_supplier_return_receives_remaining_tax_rounding() -> None:
    subtotal, tax = _calculate_supplier_return_totals(
        Decimal("3.000"),
        Decimal("30.02"),
        Decimal("1.00"),
        Decimal("2.000"),
        Decimal("20.02"),
        Decimal("0.66"),
        Decimal("1.000"),
    )

    assert subtotal == Decimal("10.00")
    assert tax == Decimal("0.34")


def test_supplier_return_cannot_exceed_unreturned_quantity() -> None:
    with pytest.raises(HTTPException) as error:
        _calculate_supplier_return_totals(
            Decimal("3.000"),
            Decimal("30.00"),
            Decimal("1.00"),
            Decimal("2.500"),
            Decimal("25.00"),
            Decimal("0.80"),
            Decimal("0.501"),
        )

    assert error.value.status_code == 409
