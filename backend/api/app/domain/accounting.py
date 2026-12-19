from dataclasses import dataclass
from decimal import Decimal

from app.domain.money import money


@dataclass(frozen=True, slots=True)
class JournalLineInput:
    account_id: str
    debit: Decimal = Decimal("0")
    credit: Decimal = Decimal("0")


@dataclass(frozen=True, slots=True)
class JournalBalance:
    debit_total: Decimal
    credit_total: Decimal
    line_count: int


def validate_journal(lines: list[JournalLineInput]) -> JournalBalance:
    if len(lines) < 2:
        raise ValueError("A journal entry must contain at least two lines")

    debit_total = Decimal("0")
    credit_total = Decimal("0")
    for line in lines:
        debit = money(line.debit, field="debit")
        credit = money(line.credit, field="credit")
        if debit < 0 or credit < 0:
            raise ValueError("Debit and credit cannot be negative")
        if (debit > 0) == (credit > 0):
            raise ValueError("Each journal line must contain either debit or credit")
        debit_total += debit
        credit_total += credit

    debit_total = money(debit_total)
    credit_total = money(credit_total)
    if debit_total != credit_total:
        raise ValueError("Journal entry is not balanced")

    return JournalBalance(
        debit_total=debit_total,
        credit_total=credit_total,
        line_count=len(lines),
    )
