from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.schemas.purchases import (
    PurchaseCreateRequest,
    PurchaseLineCreateRequest,
    PurchaseReceiveLineRequest,
    PurchaseReceiveRequest,
    SupplierCreateRequest,
    SupplierUpdateRequest,
)

PRODUCT_A = "11111111-1111-4111-8111-111111111114"
PRODUCT_B = "11111111-1111-4111-8111-111111111118"
PURCHASE_ITEM_A = "11111111-1111-4111-8111-111111111119"


def test_supplier_normalises_code_and_trims_details() -> None:
    supplier = SupplierCreateRequest(
        code=" sup-01 ",
        legal_name="  Wholesale Supplier  ",
        phone=" 0550 000 000 ",
        email=" buyer@example.test ",
    )

    assert supplier.code == "SUP-01"
    assert supplier.legal_name == "Wholesale Supplier"
    assert supplier.phone == "0550 000 000"
    assert supplier.email == "buyer@example.test"


def test_supplier_update_requires_at_least_one_field() -> None:
    with pytest.raises(ValidationError, match="At least one supplier field"):
        SupplierUpdateRequest()


def test_supplier_update_rejects_null_legal_name() -> None:
    with pytest.raises(ValidationError, match="cannot be null"):
        SupplierUpdateRequest(legal_name=None)


def test_purchase_line_normalises_exact_quantity_and_cost() -> None:
    line = PurchaseLineCreateRequest(
        product_id=PRODUCT_A,
        quantity_ordered="2.125",
        unit_cost="18.37504",
        tax_amount="2.345",
    )

    assert line.quantity_ordered == Decimal("2.125")
    assert line.unit_cost == Decimal("18.3750")
    assert line.tax_amount == Decimal("2.35")


def test_purchase_line_rejects_binary_float_input() -> None:
    with pytest.raises(ValidationError, match="decimal strings"):
        PurchaseLineCreateRequest(
            product_id=PRODUCT_A,
            quantity_ordered="2",
            unit_cost=18.375,
        )


def test_purchase_order_rejects_duplicate_product_lines() -> None:
    with pytest.raises(ValidationError, match="only appear once"):
        PurchaseCreateRequest(
            branch_id="11111111-1111-4111-8111-111111111112",
            supplier_id="11111111-1111-4111-8111-111111111120",
            items=[
                PurchaseLineCreateRequest(
                    product_id=PRODUCT_A,
                    quantity_ordered="1",
                    unit_cost="10.00",
                ),
                PurchaseLineCreateRequest(
                    product_id=PRODUCT_A,
                    quantity_ordered="2",
                    unit_cost="9.00",
                ),
            ],
        )


def test_purchase_order_accepts_multiple_products() -> None:
    request = PurchaseCreateRequest(
        branch_id="11111111-1111-4111-8111-111111111112",
        supplier_id="11111111-1111-4111-8111-111111111120",
        document_number=" INV-2026-001 ",
        items=[
            PurchaseLineCreateRequest(
                product_id=PRODUCT_A,
                quantity_ordered="5",
                unit_cost="12.5000",
            ),
            PurchaseLineCreateRequest(
                product_id=PRODUCT_B,
                quantity_ordered="3.250",
                unit_cost="8.2500",
            ),
        ],
    )

    assert request.document_number == "INV-2026-001"
    assert len(request.items) == 2


def test_receipt_quantity_rejects_binary_float() -> None:
    with pytest.raises(ValidationError, match="decimal strings"):
        PurchaseReceiveLineRequest(
            purchase_item_id=PURCHASE_ITEM_A,
            quantity_received=1.25,
        )


def test_receipt_rejects_duplicate_purchase_item_lines() -> None:
    with pytest.raises(ValidationError, match="only be received once"):
        PurchaseReceiveRequest(
            warehouse_id="11111111-1111-4111-8111-111111111117",
            items=[
                PurchaseReceiveLineRequest(
                    purchase_item_id=PURCHASE_ITEM_A,
                    quantity_received="1",
                ),
                PurchaseReceiveLineRequest(
                    purchase_item_id=PURCHASE_ITEM_A,
                    quantity_received="2",
                ),
            ],
        )
