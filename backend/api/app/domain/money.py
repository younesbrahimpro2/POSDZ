from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

CENT = Decimal("0.01")
MILLI = Decimal("0.001")


def decimal_value(value: Decimal | str | int, *, field: str) -> Decimal:
    """Parse exact input. Floats are rejected to prevent binary rounding drift."""
    if isinstance(value, bool) or isinstance(value, float):
        raise TypeError(f"{field} must be supplied as Decimal, string or integer")
    try:
        result = value if isinstance(value, Decimal) else Decimal(value)
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"{field} must be a valid decimal value") from exc
    if not result.is_finite():
        raise ValueError(f"{field} must be finite")
    return result


def money(value: Decimal | str | int, *, field: str = "amount") -> Decimal:
    amount = decimal_value(value, field=field)
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def quantity(value: Decimal | str | int, *, field: str = "quantity") -> Decimal:
    amount = decimal_value(value, field=field)
    return amount.quantize(MILLI, rounding=ROUND_HALF_UP)
