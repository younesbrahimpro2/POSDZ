from decimal import Decimal

import pytest

from app.domain.accounting import JournalLineInput, validate_journal


def test_balanced_journal_is_accepted() -> None:
    result = validate_journal([
        JournalLineInput("cash", debit=Decimal("100.00")),
        JournalLineInput("sales", credit=Decimal("100.00")),
    ])

    assert result.debit_total == Decimal("100.00")
    assert result.credit_total == Decimal("100.00")
    assert result.line_count == 2


def test_unbalanced_journal_is_rejected() -> None:
    with pytest.raises(ValueError, match="not balanced"):
        validate_journal([
            JournalLineInput("cash", debit=Decimal("100.00")),
            JournalLineInput("sales", credit=Decimal("99.99")),
        ])


def test_line_cannot_have_both_debit_and_credit() -> None:
    with pytest.raises(ValueError, match="either debit or credit"):
        validate_journal([
            JournalLineInput("cash", debit=Decimal("1"), credit=Decimal("1")),
            JournalLineInput("sales", credit=Decimal("2")),
        ])
