from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.schemas.products import ProductCreateRequest, ProductUpdateRequest


def test_product_create_normalises_decimal_string_price() -> None:
    payload = ProductCreateRequest(
        sku="SKU-001",
        name="Thermal paper roll",
        selling_price="125.50",
        cost_price="80.00",
    )

    assert payload.selling_price == Decimal("125.50")
    assert payload.cost_price == Decimal("80.00")


def test_product_create_rejects_float_price_input() -> None:
    with pytest.raises(ValidationError, match="decimal strings"):
        ProductCreateRequest(
            sku="SKU-001",
            name="Thermal paper roll",
            selling_price=125.5,
        )


def test_product_update_can_deactivate_without_deleting() -> None:
    payload = ProductUpdateRequest(is_active=False)

    assert payload.model_dump(exclude_unset=True) == {"is_active": False}


def test_product_update_rejects_float_price_input() -> None:
    with pytest.raises(ValidationError, match="decimal strings"):
        ProductUpdateRequest(selling_price=20.0)

def test_product_update_rejects_null_selling_price() -> None:
    with pytest.raises(ValidationError, match="selling_price cannot be null"):
        ProductUpdateRequest(selling_price=None)

def test_product_cost_price_preserves_four_decimal_places() -> None:
    payload = ProductCreateRequest(
        sku="SKU-COST",
        name="Cost precision test",
        selling_price="100.00",
        cost_price="25.1234",
    )
    assert payload.cost_price == Decimal("25.1234")
