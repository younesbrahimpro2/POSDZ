from decimal import Decimal

import pytest
from fastapi import HTTPException

from app.api.routes.purchases import _validate_purchase_cancellation


@pytest.mark.parametrize("purchase_status", ["draft", "ordered"])
def test_draft_or_confirmed_purchase_can_be_cancelled_before_receipt(
    purchase_status: str,
) -> None:
    _validate_purchase_cancellation(purchase_status, Decimal("0"), False)


@pytest.mark.parametrize("purchase_status", ["part_received", "received", "cancelled"])
def test_non_cancellable_purchase_states_are_rejected(
    purchase_status: str,
) -> None:
    with pytest.raises(HTTPException) as error:
        _validate_purchase_cancellation(purchase_status, Decimal("0"), False)

    assert error.value.status_code == 409


def test_purchase_with_received_quantity_cannot_be_cancelled() -> None:
    with pytest.raises(HTTPException, match="received quantities"):
        _validate_purchase_cancellation("ordered", Decimal("0.001"), False)


def test_purchase_with_posted_receipt_cannot_be_cancelled() -> None:
    with pytest.raises(HTTPException, match="posted receipt"):
        _validate_purchase_cancellation("ordered", Decimal("0"), True)
