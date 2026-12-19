from decimal import Decimal

from pydantic import ValidationError
import pytest

from app.schemas.stock_transfers import StockTransferCreateRequest, StockTransferLineCreate


SOURCE = "11111111-1111-4111-8111-111111111117"
DESTINATION = "11111111-1111-4111-8111-111111111118"
PRODUCT_A = "11111111-1111-4111-8111-111111111114"
PRODUCT_B = "11111111-1111-4111-8111-111111111115"


def test_stock_transfer_accepts_exact_fractional_quantities() -> None:
    request = StockTransferCreateRequest(
        source_warehouse_id=SOURCE,
        destination_warehouse_id=DESTINATION,
        items=[
            {"product_id": PRODUCT_A, "quantity": "2.125"},
            {"product_id": PRODUCT_B, "quantity": "0.750"},
        ],
    )

    assert request.items[0].quantity == Decimal("2.125")
    assert request.items[1].quantity == Decimal("0.750")


def test_stock_transfer_rejects_binary_float_quantity() -> None:
    with pytest.raises(ValidationError, match="decimal strings"):
        StockTransferLineCreate(product_id=PRODUCT_A, quantity=1.25)


def test_stock_transfer_rejects_quantity_rounding_to_zero() -> None:
    with pytest.raises(ValidationError, match="greater than zero"):
        StockTransferLineCreate(product_id=PRODUCT_A, quantity="0.0004")


def test_stock_transfer_rejects_same_warehouse() -> None:
    with pytest.raises(ValidationError, match="must be different"):
        StockTransferCreateRequest(
            source_warehouse_id=SOURCE,
            destination_warehouse_id=SOURCE,
            items=[{"product_id": PRODUCT_A, "quantity": "1"}],
        )


def test_stock_transfer_rejects_duplicate_product_lines() -> None:
    with pytest.raises(ValidationError, match="only appear once"):
        StockTransferCreateRequest(
            source_warehouse_id=SOURCE,
            destination_warehouse_id=DESTINATION,
            items=[
                {"product_id": PRODUCT_A, "quantity": "1"},
                {"product_id": PRODUCT_A, "quantity": "2"},
            ],
        )


def test_stock_transfer_trims_optional_note() -> None:
    request = StockTransferCreateRequest(
        source_warehouse_id=SOURCE,
        destination_warehouse_id=DESTINATION,
        note="  Replenish branch  ",
        items=[{"product_id": PRODUCT_A, "quantity": "1.000"}],
    )

    assert request.note == "Replenish branch"
