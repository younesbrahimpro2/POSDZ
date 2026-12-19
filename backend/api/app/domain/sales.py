from dataclasses import dataclass
from decimal import Decimal

from app.domain.money import money, quantity


@dataclass(frozen=True, slots=True)
class SaleLineInput:
    product_id: str
    quantity: Decimal
    unit_price: Decimal
    discount_amount: Decimal
    tax_rate: Decimal


@dataclass(frozen=True, slots=True)
class SaleLineTotal:
    product_id: str
    quantity: Decimal
    gross_amount: Decimal
    discount_amount: Decimal
    taxable_amount: Decimal
    tax_amount: Decimal
    total_amount: Decimal


@dataclass(frozen=True, slots=True)
class SaleTotals:
    subtotal: Decimal
    discount_total: Decimal
    tax_total: Decimal
    total_amount: Decimal
    lines: tuple[SaleLineTotal, ...]


def calculate_sale(lines: list[SaleLineInput]) -> SaleTotals:
    if not lines:
        raise ValueError("A sale must contain at least one line")

    calculated: list[SaleLineTotal] = []
    for line in lines:
        qty = quantity(line.quantity)
        unit_price = money(line.unit_price, field="unit_price")
        discount = money(line.discount_amount, field="discount_amount")
        rate = line.tax_rate

        if qty <= 0:
            raise ValueError("Quantity must be greater than zero")
        if unit_price < 0 or discount < 0:
            raise ValueError("Price and discount cannot be negative")
        if not rate.is_finite() or rate < 0 or rate > 1:
            raise ValueError("Tax rate must be between 0 and 1")

        gross = money(qty * unit_price, field="gross_amount")
        if discount > gross:
            raise ValueError("Discount cannot exceed the line gross amount")
        taxable = money(gross - discount, field="taxable_amount")
        tax = money(taxable * rate, field="tax_amount")
        total = money(taxable + tax, field="line_total")
        calculated.append(SaleLineTotal(
            product_id=line.product_id,
            quantity=qty,
            gross_amount=gross,
            discount_amount=discount,
            taxable_amount=taxable,
            tax_amount=tax,
            total_amount=total,
        ))

    subtotal = money(sum((item.gross_amount for item in calculated), Decimal("0")))
    discount_total = money(sum((item.discount_amount for item in calculated), Decimal("0")))
    tax_total = money(sum((item.tax_amount for item in calculated), Decimal("0")))
    total_amount = money(sum((item.total_amount for item in calculated), Decimal("0")))

    return SaleTotals(
        subtotal=subtotal,
        discount_total=discount_total,
        tax_total=tax_total,
        total_amount=total_amount,
        lines=tuple(calculated),
    )
