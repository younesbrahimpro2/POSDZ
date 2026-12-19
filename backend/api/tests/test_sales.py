from decimal import Decimal

import pytest

from app.domain.sales import SaleLineInput, calculate_sale


def test_sale_totals_use_exact_decimal_rounding() -> None:
    result = calculate_sale([
        SaleLineInput(
            product_id="p-1",
            quantity=Decimal("2"),
            unit_price=Decimal("100.00"),
            discount_amount=Decimal("10"),
            tax_rate=Decimal("0.19"),
        )
    ])

    assert result.subtotal == Decimal("200.00")
    assert result.discount_total == Decimal("10.00")
    assert result.tax_total == Decimal("36.10")
    assert result.total_amount == Decimal("226.10")


def test_discount_cannot_exceed_line_amount() -> None:
    with pytest.raises(ValueError, match="Discount cannot exceed"):
        calculate_sale([
            SaleLineInput("p-1", Decimal("1"), Decimal("10"), Decimal("11"), Decimal("0"))
        ])


def test_float_money_is_rejected() -> None:
    with pytest.raises(TypeError, match="Decimal, string or integer"):
        calculate_sale([
            SaleLineInput("p-1", Decimal("1"), 0.1, Decimal("0"), Decimal("0"))  # type: ignore[arg-type]
        ])
