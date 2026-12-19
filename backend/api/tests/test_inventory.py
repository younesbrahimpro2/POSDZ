from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.schemas.inventory import InventoryAdjustmentRequest, WarehouseCreateRequest


def test_inventory_adjustment_accepts_exact_quantity_string() -> None:
    request = InventoryAdjustmentRequest(
        product_id="11111111-1111-4111-8111-111111111114",
        warehouse_id="11111111-1111-4111-8111-111111111117",
        quantity_delta="2.125",
        unit_cost="18.3750",
        reason="Opening count",
    )

    assert request.quantity_delta == Decimal("2.125")
    assert request.unit_cost == Decimal("18.3750")


def test_inventory_adjustment_rejects_binary_float() -> None:
    with pytest.raises(ValidationError, match="decimal strings"):
        InventoryAdjustmentRequest(
            product_id="11111111-1111-4111-8111-111111111114",
            warehouse_id="11111111-1111-4111-8111-111111111117",
            quantity_delta=1.25,
            reason="Opening count",
        )


def test_inventory_adjustment_rejects_quantity_rounding_to_zero() -> None:
    with pytest.raises(ValidationError, match="must not round to zero"):
        InventoryAdjustmentRequest(
            product_id="11111111-1111-4111-8111-111111111114",
            warehouse_id="11111111-1111-4111-8111-111111111117",
            quantity_delta="0.0004",
            reason="Opening count",
        )


def test_warehouse_create_normalises_required_text() -> None:
    request = WarehouseCreateRequest(
        branch_id="11111111-1111-4111-8111-111111111112",
        code=" MAIN-WH ",
        name=" Main warehouse ",
    )

    assert request.code == "MAIN-WH"
    assert request.name == "Main warehouse"
