import hashlib
import json
from decimal import Decimal
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import Principal, require_permission
from app.core.database import get_db
from app.domain.money import money
from app.schemas.purchases import (
    PurchaseCreateRequest,
    PurchaseItemResponse,
    PurchaseReceiptItemResponse,
    PurchaseReceiptResponse,
    PurchaseReceiveRequest,
    PurchaseResponse,
    PurchaseSummaryResponse,
    SupplierCreateRequest,
    SupplierResponse,
    SupplierUpdateRequest,
)

router = APIRouter(prefix="/purchases", tags=["purchases"])
DbSession = Annotated[AsyncSession, Depends(get_db)]
IdempotencyHeader = Annotated[
    str,
    Header(alias="Idempotency-Key", min_length=8, max_length=128),
]


def _fingerprint(value: dict) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


async def _lock_idempotency_key(
    db: AsyncSession,
    organization_id: UUID,
    idempotency_key: str,
) -> None:
    # Serialise concurrent retries using the same organisation/key pair.
    lock_key = f"{organization_id}:{idempotency_key}"
    await db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:lock_key, 0))"),
        {"lock_key": lock_key},
    )


def _validate_purchase_cancellation(
    purchase_status: str,
    received_quantity: Decimal,
    has_receipt: bool,
) -> None:
    if purchase_status not in {"draft", "ordered"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only draft or confirmed orders with no received goods can be cancelled",
        )
    if received_quantity > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A purchase order with received quantities cannot be cancelled",
        )
    if has_receipt:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A purchase order with a posted receipt cannot be cancelled",
        )


def _purchase_fingerprint(payload: PurchaseCreateRequest) -> str:
    return _fingerprint({
        "branch_id": str(payload.branch_id),
        "supplier_id": str(payload.supplier_id),
        "document_number": payload.document_number,
        "items": [
            {
                "product_id": str(item.product_id),
                "quantity_ordered": str(item.quantity_ordered),
                "unit_cost": str(item.unit_cost),
                "tax_amount": str(item.tax_amount),
            }
            for item in sorted(payload.items, key=lambda line: str(line.product_id))
        ],
    })


def _receipt_fingerprint(payload: PurchaseReceiveRequest) -> str:
    return _fingerprint({
        "warehouse_id": str(payload.warehouse_id),
        "supplier_delivery_note": payload.supplier_delivery_note,
        "items": [
            {
                "purchase_item_id": str(item.purchase_item_id),
                "quantity_received": str(item.quantity_received),
            }
            for item in sorted(payload.items, key=lambda line: str(line.purchase_item_id))
        ],
    })


async def _write_purchase_event(
    db: AsyncSession,
    principal: Principal,
    aggregate_type: str,
    aggregate_id: UUID,
    event_type: str,
    metadata: dict,
) -> None:
    payload = {
        "organization_id": str(principal.organization_id),
        "aggregate_id": str(aggregate_id),
        **metadata,
    }
    await db.execute(
        text("""
            INSERT INTO audit_events
                (organization_id, actor_user_id, action, subject_type, subject_id, metadata)
            VALUES
                (:organization_id, :actor_user_id, :action, :subject_type, :subject_id,
                 CAST(:metadata AS jsonb))
        """),
        {
            "organization_id": principal.organization_id,
            "actor_user_id": principal.user_id,
            "action": event_type.lower(),
            "subject_type": aggregate_type,
            "subject_id": aggregate_id,
            "metadata": json.dumps(payload),
        },
    )
    await db.execute(
        text("""
            INSERT INTO outbox_events
                (organization_id, aggregate_type, aggregate_id, event_type, payload)
            VALUES
                (:organization_id, :aggregate_type, :aggregate_id, :event_type,
                 CAST(:payload AS jsonb))
        """),
        {
            "organization_id": principal.organization_id,
            "aggregate_type": aggregate_type,
            "aggregate_id": aggregate_id,
            "event_type": event_type,
            "payload": json.dumps(payload),
        },
    )


async def _purchase_detail(
    db: AsyncSession,
    organization_id: UUID,
    purchase_id: UUID,
) -> PurchaseResponse:
    result = await db.execute(
        text("""
            SELECT purchase.id, purchase.branch_id, purchase.supplier_id,
                   supplier.legal_name AS supplier_name, purchase.document_number,
                   purchase.status, purchase.currency_code, purchase.subtotal,
                   purchase.tax_total, purchase.total_amount, purchase.created_at,
                   purchase.received_at
              FROM purchases AS purchase
              JOIN suppliers AS supplier
                ON supplier.id = purchase.supplier_id
               AND supplier.organization_id = purchase.organization_id
             WHERE purchase.id = :purchase_id
               AND purchase.organization_id = :organization_id
        """),
        {"purchase_id": purchase_id, "organization_id": organization_id},
    )
    header = result.mappings().first()
    if header is None:
        raise HTTPException(status_code=404, detail="Purchase order not found")

    items_result = await db.execute(
        text("""
            SELECT item.id, item.product_id, product.sku,
                   product.name AS product_name, item.quantity_ordered,
                   item.quantity_received, item.unit_cost, item.tax_amount
              FROM purchase_items AS item
              JOIN products AS product
                ON product.id = item.product_id
               AND product.organization_id = item.organization_id
             WHERE item.purchase_id = :purchase_id
               AND item.organization_id = :organization_id
             ORDER BY product.name, item.id
        """),
        {"purchase_id": purchase_id, "organization_id": organization_id},
    )
    return PurchaseResponse(
        **dict(header),
        items=[
            PurchaseItemResponse(**dict(row))
            for row in items_result.mappings().all()
        ],
    )


async def _receipt_detail(
    db: AsyncSession,
    organization_id: UUID,
    receipt_id: UUID,
) -> PurchaseReceiptResponse:
    result = await db.execute(
        text("""
            SELECT id, purchase_id, receipt_number, warehouse_id, journal_entry_id,
                   supplier_delivery_note, subtotal, tax_total, total_amount, created_at
              FROM purchase_receipts
             WHERE id = :receipt_id
               AND organization_id = :organization_id
        """),
        {"receipt_id": receipt_id, "organization_id": organization_id},
    )
    header = result.mappings().first()
    if header is None:
        raise HTTPException(status_code=404, detail="Purchase receipt not found")

    items_result = await db.execute(
        text("""
            SELECT receipt_item.id, receipt_item.purchase_item_id,
                   receipt_item.product_id, product.name AS product_name,
                   receipt_item.quantity_received, receipt_item.unit_cost,
                   receipt_item.subtotal, receipt_item.tax_amount,
                   receipt_item.total_amount
              FROM purchase_receipt_items AS receipt_item
              JOIN products AS product
                ON product.id = receipt_item.product_id
               AND product.organization_id = receipt_item.organization_id
             WHERE receipt_item.receipt_id = :receipt_id
               AND receipt_item.organization_id = :organization_id
             ORDER BY product.name, receipt_item.id
        """),
        {"receipt_id": receipt_id, "organization_id": organization_id},
    )
    return PurchaseReceiptResponse(
        **dict(header),
        items=[
            PurchaseReceiptItemResponse(**dict(row))
            for row in items_result.mappings().all()
        ],
    )


@router.get(
    "/suppliers",
    response_model=list[SupplierResponse],
    summary="List suppliers",
)
async def list_suppliers(
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("purchases:read"))],
    include_inactive: bool = False,
):
    result = await db.execute(
        text("""
            SELECT id, code, legal_name, phone, email, tax_identifier, is_active, created_at
              FROM suppliers
             WHERE organization_id = :organization_id
               AND (:include_inactive OR is_active = TRUE)
             ORDER BY legal_name, code
        """),
        {
            "organization_id": principal.organization_id,
            "include_inactive": include_inactive,
        },
    )
    return [SupplierResponse(**dict(row)) for row in result.mappings().all()]


@router.post(
    "/suppliers",
    response_model=SupplierResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a supplier",
)
async def create_supplier(
    payload: SupplierCreateRequest,
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("purchases:write"))],
):
    supplier_id = uuid4()
    try:
        result = await db.execute(
            text("""
                INSERT INTO suppliers (
                    id, organization_id, code, legal_name, phone, email, tax_identifier
                )
                VALUES (
                    :id, :organization_id, :code, :legal_name, :phone, :email, :tax_identifier
                )
                RETURNING id, code, legal_name, phone, email, tax_identifier, is_active, created_at
            """),
            {
                "id": supplier_id,
                "organization_id": principal.organization_id,
                **payload.model_dump(),
            },
        )
        row = result.mappings().one()
        await _write_purchase_event(
            db, principal, "supplier", supplier_id, "SupplierCreated",
            {"code": payload.code, "legal_name": payload.legal_name},
        )
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Supplier code already exists in this organisation",
        ) from exc
    return SupplierResponse(**dict(row))


@router.patch(
    "/suppliers/{supplier_id}",
    response_model=SupplierResponse,
    summary="Update supplier details or deactivate a supplier",
)
async def update_supplier(
    supplier_id: UUID,
    payload: SupplierUpdateRequest,
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("purchases:write"))],
):
    changes = payload.model_dump(exclude_unset=True)
    assignments = ", ".join(f"{field} = :{field}" for field in changes)
    try:
        result = await db.execute(
            text(f"""
                UPDATE suppliers
                   SET {assignments}
                 WHERE id = :supplier_id
                   AND organization_id = :organization_id
                RETURNING id, code, legal_name, phone, email, tax_identifier, is_active, created_at
            """),
            {
                **changes,
                "supplier_id": supplier_id,
                "organization_id": principal.organization_id,
            },
        )
        row = result.mappings().first()
        if row is None:
            await db.rollback()
            raise HTTPException(status_code=404, detail="Supplier not found")
        await _write_purchase_event(
            db,
            principal,
            "supplier",
            supplier_id,
            "SupplierUpdated",
            {"changed_fields": sorted(changes)},
        )
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Supplier update conflicts with existing organisation data",
        ) from exc
    return SupplierResponse(**dict(row))


@router.get(
    "",
    response_model=list[PurchaseSummaryResponse],
    summary="List purchase orders",
)
async def list_purchases(
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("purchases:read"))],
    limit: int = Query(default=100, ge=1, le=500),
):
    result = await db.execute(
        text("""
            SELECT purchase.id, purchase.branch_id, purchase.supplier_id,
                   supplier.legal_name AS supplier_name, purchase.document_number,
                   purchase.status, purchase.currency_code, purchase.subtotal,
                   purchase.tax_total, purchase.total_amount, purchase.created_at,
                   purchase.received_at, COUNT(item.id)::INTEGER AS item_count
              FROM purchases AS purchase
              JOIN suppliers AS supplier
                ON supplier.id = purchase.supplier_id
               AND supplier.organization_id = purchase.organization_id
              LEFT JOIN purchase_items AS item
                ON item.purchase_id = purchase.id
               AND item.organization_id = purchase.organization_id
             WHERE purchase.organization_id = :organization_id
             GROUP BY purchase.id, supplier.legal_name
             ORDER BY purchase.created_at DESC, purchase.id DESC
             LIMIT :limit
        """),
        {"organization_id": principal.organization_id, "limit": limit},
    )
    return [
        PurchaseSummaryResponse(**dict(row))
        for row in result.mappings().all()
    ]


@router.post(
    "",
    response_model=PurchaseResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a draft purchase order",
)
async def create_purchase(
    payload: PurchaseCreateRequest,
    idempotency_key: IdempotencyHeader,
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("purchases:write"))],
):
    organization_id = principal.organization_id
    fingerprint = _purchase_fingerprint(payload)
    await _lock_idempotency_key(db, organization_id, idempotency_key)

    existing_result = await db.execute(
        text("""
            SELECT id, request_fingerprint
              FROM purchases
             WHERE organization_id = :organization_id
               AND idempotency_key = :idempotency_key
        """),
        {"organization_id": organization_id, "idempotency_key": idempotency_key},
    )
    existing = existing_result.mappings().first()
    if existing is not None:
        if existing["request_fingerprint"] != fingerprint:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Idempotency key was already used for a different purchase order",
            )
        return await _purchase_detail(db, organization_id, existing["id"])

    supplier_result = await db.execute(
        text("""
            SELECT id
              FROM suppliers
             WHERE id = :supplier_id
               AND organization_id = :organization_id
               AND is_active = TRUE
             FOR SHARE
        """),
        {"supplier_id": payload.supplier_id, "organization_id": organization_id},
    )
    if supplier_result.first() is None:
        raise HTTPException(status_code=404, detail="Active supplier not found")

    branch_result = await db.execute(
        text("""
            SELECT id
              FROM branches
             WHERE id = :branch_id
               AND organization_id = :organization_id
             FOR SHARE
        """),
        {"branch_id": payload.branch_id, "organization_id": organization_id},
    )
    if branch_result.first() is None:
        raise HTTPException(status_code=404, detail="Branch not found")

    product_ids = sorted({item.product_id for item in payload.items}, key=str)
    products_result = await db.execute(
        text("""
            SELECT id
              FROM products
             WHERE organization_id = :organization_id
               AND id = ANY(:product_ids)
               AND is_active = TRUE
             ORDER BY id
             FOR UPDATE
        """),
        {"organization_id": organization_id, "product_ids": product_ids},
    )
    found_products = {row["id"] for row in products_result.mappings().all()}
    if found_products != set(product_ids):
        raise HTTPException(status_code=404, detail="One or more active products were not found")

    purchase_id = uuid4()
    subtotals = [
        money(item.quantity_ordered * item.unit_cost)
        for item in payload.items
    ]
    subtotal = money(sum(subtotals, Decimal("0")))
    tax_total = money(sum(
        (item.tax_amount for item in payload.items),
        Decimal("0"),
    ))
    total_amount = money(subtotal + tax_total)

    try:
        await db.execute(
            text("""
                INSERT INTO purchases (
                    id, organization_id, branch_id, supplier_id, document_number,
                    status, currency_code, subtotal, tax_total, total_amount,
                    idempotency_key, request_fingerprint, created_by
                )
                VALUES (
                    :id, :organization_id, :branch_id, :supplier_id, :document_number,
                    'draft', 'DZD', :subtotal, :tax_total, :total_amount,
                    :idempotency_key, :request_fingerprint, :created_by
                )
            """),
            {
                "id": purchase_id,
                "organization_id": organization_id,
                "branch_id": payload.branch_id,
                "supplier_id": payload.supplier_id,
                "document_number": payload.document_number,
                "subtotal": subtotal,
                "tax_total": tax_total,
                "total_amount": total_amount,
                "idempotency_key": idempotency_key,
                "request_fingerprint": fingerprint,
                "created_by": principal.user_id,
            },
        )
        for item in payload.items:
            await db.execute(
                text("""
                    INSERT INTO purchase_items (
                        organization_id, purchase_id, product_id, quantity_ordered,
                        quantity_received, unit_cost, tax_amount
                    )
                    VALUES (
                        :organization_id, :purchase_id, :product_id, :quantity_ordered,
                        0, :unit_cost, :tax_amount
                    )
                """),
                {
                    "organization_id": organization_id,
                    "purchase_id": purchase_id,
                    "product_id": item.product_id,
                    "quantity_ordered": item.quantity_ordered,
                    "unit_cost": item.unit_cost,
                    "tax_amount": item.tax_amount,
                },
            )
        await _write_purchase_event(
            db,
            principal,
            "purchase",
            purchase_id,
            "PurchaseOrderCreated",
            {
                "supplier_id": str(payload.supplier_id),
                "branch_id": str(payload.branch_id),
                "item_count": len(payload.items),
                "total_amount": str(total_amount),
            },
        )
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Purchase order conflicts with an existing reference or idempotency key",
        ) from exc

    return await _purchase_detail(db, organization_id, purchase_id)


@router.post(
    "/{purchase_id}/cancel",
    response_model=PurchaseResponse,
    summary="Cancel a draft or confirmed purchase order before goods are received",
)
async def cancel_purchase_order(
    purchase_id: UUID,
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("purchases:write"))],
):
    organization_id = principal.organization_id
    try:
        result = await db.execute(
            text("""
                SELECT id, status
                  FROM purchases
                 WHERE id = :purchase_id
                   AND organization_id = :organization_id
                 FOR UPDATE
            """),
            {"purchase_id": purchase_id, "organization_id": organization_id},
        )
        purchase = result.mappings().first()
        if purchase is None:
            raise HTTPException(status_code=404, detail="Purchase order not found")
        if purchase["status"] == "cancelled":
            await db.commit()
            return await _purchase_detail(db, organization_id, purchase_id)
        received_result = await db.execute(
            text("""
                SELECT COALESCE(SUM(quantity_received), 0)
                  FROM purchase_items
                 WHERE purchase_id = :purchase_id
                   AND organization_id = :organization_id
            """),
            {"purchase_id": purchase_id, "organization_id": organization_id},
        )
        received_quantity = Decimal(received_result.scalar_one())

        receipt_result = await db.execute(
            text("""
                SELECT EXISTS (
                    SELECT 1
                      FROM purchase_receipts
                     WHERE purchase_id = :purchase_id
                       AND organization_id = :organization_id
                )
            """),
            {"purchase_id": purchase_id, "organization_id": organization_id},
        )
        _validate_purchase_cancellation(
            purchase["status"],
            received_quantity,
            bool(receipt_result.scalar_one()),
        )

        await db.execute(
            text("""
                UPDATE purchases
                   SET status = 'cancelled'
                 WHERE id = :purchase_id
                   AND organization_id = :organization_id
            """),
            {"purchase_id": purchase_id, "organization_id": organization_id},
        )
        await _write_purchase_event(
            db, principal, "purchase", purchase_id, "PurchaseOrderCancelled", {},
        )
        await db.commit()
    except HTTPException:
        await db.rollback()
        raise
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Purchase order could not be cancelled because it conflicts "
                "with related records"
            ),
        ) from exc
    return await _purchase_detail(db, organization_id, purchase_id)


@router.get(
    "/{purchase_id}",
    response_model=PurchaseResponse,
    summary="Read a purchase order and its items",
)
async def get_purchase(
    purchase_id: UUID,
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("purchases:read"))],
):
    return await _purchase_detail(db, principal.organization_id, purchase_id)


@router.post(
    "/{purchase_id}/order",
    response_model=PurchaseResponse,
    summary="Confirm a draft purchase order",
)
async def confirm_purchase_order(
    purchase_id: UUID,
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("purchases:write"))],
):
    try:
        result = await db.execute(
            text("""
                SELECT id, status
                  FROM purchases
                 WHERE id = :purchase_id
                   AND organization_id = :organization_id
                 FOR UPDATE
            """),
            {
                "purchase_id": purchase_id,
                "organization_id": principal.organization_id,
            },
        )
        purchase = result.mappings().first()
        if purchase is None:
            raise HTTPException(status_code=404, detail="Purchase order not found")
        if purchase["status"] == "ordered":
            await db.commit()
            return await _purchase_detail(db, principal.organization_id, purchase_id)
        if purchase["status"] != "draft":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Only draft purchase orders can be confirmed",
            )

        await db.execute(
            text("""
                UPDATE purchases
                   SET status = 'ordered'
                 WHERE id = :purchase_id AND organization_id = :organization_id
            """),
            {
                "purchase_id": purchase_id,
                "organization_id": principal.organization_id,
            },
        )
        await _write_purchase_event(
            db, principal, "purchase", purchase_id, "PurchaseOrderConfirmed", {},
        )
        await db.commit()
    except HTTPException:
        await db.rollback()
        raise
    return await _purchase_detail(db, principal.organization_id, purchase_id)


@router.get(
    "/{purchase_id}/receipts",
    response_model=list[PurchaseReceiptResponse],
    summary="List immutable receipts for a purchase order",
)
async def list_purchase_receipts(
    purchase_id: UUID,
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("purchases:read"))],
):
    purchase_result = await db.execute(
        text("""
            SELECT id FROM purchases
             WHERE id = :purchase_id AND organization_id = :organization_id
        """),
        {"purchase_id": purchase_id, "organization_id": principal.organization_id},
    )
    if purchase_result.first() is None:
        raise HTTPException(status_code=404, detail="Purchase order not found")

    receipts_result = await db.execute(
        text("""
            SELECT id
              FROM purchase_receipts
             WHERE organization_id = :organization_id
               AND purchase_id = :purchase_id
             ORDER BY created_at DESC, id DESC
        """),
        {"organization_id": principal.organization_id, "purchase_id": purchase_id},
    )
    return [
        await _receipt_detail(db, principal.organization_id, row["id"])
        for row in receipts_result.mappings().all()
    ]


@router.post(
    "/{purchase_id}/receipts",
    response_model=PurchaseReceiptResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Receive purchase items into a warehouse and post the payable journal",
)
async def receive_purchase(
    purchase_id: UUID,
    payload: PurchaseReceiveRequest,
    idempotency_key: IdempotencyHeader,
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("purchases:write"))],
):
    organization_id = principal.organization_id
    fingerprint = _receipt_fingerprint(payload)
    await _lock_idempotency_key(db, organization_id, idempotency_key)

    existing_result = await db.execute(
        text("""
            SELECT id, request_fingerprint
              FROM purchase_receipts
             WHERE organization_id = :organization_id
               AND idempotency_key = :idempotency_key
        """),
        {"organization_id": organization_id, "idempotency_key": idempotency_key},
    )
    existing = existing_result.mappings().first()
    if existing is not None:
        if existing["request_fingerprint"] != fingerprint:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Idempotency key was already used for a different receipt",
            )
        return await _receipt_detail(db, organization_id, existing["id"])

    try:
        purchase_result = await db.execute(
            text("""
                SELECT id, branch_id, supplier_id, status
                  FROM purchases
                 WHERE id = :purchase_id
                   AND organization_id = :organization_id
                 FOR UPDATE
            """),
            {"purchase_id": purchase_id, "organization_id": organization_id},
        )
        purchase = purchase_result.mappings().first()
        if purchase is None:
            raise HTTPException(status_code=404, detail="Purchase order not found")
        if purchase["status"] not in {"ordered", "part_received"}:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Only confirmed purchase orders can receive stock",
            )

        all_items_result = await db.execute(
            text("""
                SELECT item.id, item.product_id
                  FROM purchase_items AS item
                 WHERE item.organization_id = :organization_id
                   AND item.purchase_id = :purchase_id
                 ORDER BY item.product_id, item.id
            """),
            {"organization_id": organization_id, "purchase_id": purchase_id},
        )
        purchase_item_rows = all_items_result.mappings().all()
        requested_ids = {item.purchase_item_id for item in payload.items}
        requested_items = [
            row for row in purchase_item_rows if row["id"] in requested_ids
        ]
        if len(requested_items) != len(requested_ids):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="One or more purchase items were not found on this order",
            )

        product_ids = sorted({row["product_id"] for row in requested_items}, key=str)
        product_lock = await db.execute(
            text("""
                SELECT id
                  FROM products
                 WHERE organization_id = :organization_id
                   AND id = ANY(:product_ids)
                 ORDER BY id
                 FOR UPDATE
            """),
            {"organization_id": organization_id, "product_ids": product_ids},
        )
        locked_products = {row["id"] for row in product_lock.mappings().all()}
        if locked_products != set(product_ids):
            raise HTTPException(status_code=404, detail="A purchase product no longer exists")

        warehouse_result = await db.execute(
            text("""
                SELECT id, branch_id
                  FROM warehouses
                 WHERE id = :warehouse_id
                   AND organization_id = :organization_id
                   AND is_active = TRUE
                 FOR UPDATE
            """),
            {"warehouse_id": payload.warehouse_id, "organization_id": organization_id},
        )
        warehouse = warehouse_result.mappings().first()
        if warehouse is None:
            raise HTTPException(status_code=404, detail="Active warehouse not found")
        if warehouse["branch_id"] != purchase["branch_id"]:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="The receiving warehouse must belong to the purchase branch",
            )

        locked_items_result = await db.execute(
            text("""
                SELECT item.id, item.product_id, item.quantity_ordered,
                       item.quantity_received, item.unit_cost, item.tax_amount,
                       product.name AS product_name
                  FROM purchase_items AS item
                  JOIN products AS product
                    ON product.id = item.product_id
                   AND product.organization_id = item.organization_id
                 WHERE item.organization_id = :organization_id
                   AND item.purchase_id = :purchase_id
                 ORDER BY item.product_id, item.id
                 FOR UPDATE OF item
            """),
            {"organization_id": organization_id, "purchase_id": purchase_id},
        )
        all_locked_items = locked_items_result.mappings().all()
        item_by_id = {row["id"]: dict(row) for row in all_locked_items}

        allocated_tax_result = await db.execute(
            text("""
                SELECT purchase_item_id, SUM(tax_amount) AS allocated_tax
                  FROM purchase_receipt_items
                 WHERE organization_id = :organization_id
                   AND purchase_id = :purchase_id
                 GROUP BY purchase_item_id
            """),
            {"organization_id": organization_id, "purchase_id": purchase_id},
        )
        allocated_tax = {
            row["purchase_item_id"]: Decimal(row["allocated_tax"])
            for row in allocated_tax_result.mappings().all()
        }

        receive_quantities = {
            item.purchase_item_id: item.quantity_received
            for item in payload.items
        }
        receipt_lines: list[dict] = []
        for item_id, received_quantity in receive_quantities.items():
            item = item_by_id[item_id]
            ordered_quantity = Decimal(item["quantity_ordered"])
            already_received = Decimal(item["quantity_received"])
            remaining_quantity = ordered_quantity - already_received
            if received_quantity > remaining_quantity:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Received quantity exceeds the remaining quantity on the purchase order",
                )
            remaining_tax = money(
                Decimal(item["tax_amount"]) - allocated_tax.get(item_id, Decimal("0"))
            )
            if received_quantity == remaining_quantity:
                allocated_tax_amount = remaining_tax
            else:
                allocated_tax_amount = min(
                    remaining_tax,
                    money(Decimal(item["tax_amount"]) * received_quantity / ordered_quantity),
                )
            line_subtotal = money(received_quantity * Decimal(item["unit_cost"]))
            line_total = money(line_subtotal + allocated_tax_amount)
            receipt_lines.append({
                "purchase_item_id": item_id,
                "product_id": item["product_id"],
                "product_name": item["product_name"],
                "quantity_received": received_quantity,
                "unit_cost": Decimal(item["unit_cost"]),
                "subtotal": line_subtotal,
                "tax_amount": allocated_tax_amount,
                "total_amount": line_total,
            })

        subtotal = money(sum(
            (line["subtotal"] for line in receipt_lines), Decimal("0")
        ))
        tax_total = money(sum(
            (line["tax_amount"] for line in receipt_lines), Decimal("0")
        ))
        total_amount = money(subtotal + tax_total)
        if subtotal <= 0 or total_amount <= 0:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="A purchase receipt must have a positive value",
            )

        mapping_result = await db.execute(
            text("""
                SELECT inventory_account_id, accounts_payable_account_id, input_tax_account_id
                  FROM organization_accounting_mappings
                 WHERE organization_id = :organization_id
                 FOR UPDATE
            """),
            {"organization_id": organization_id},
        )
        mapping = mapping_result.mappings().first()
        if mapping is None or mapping["accounts_payable_account_id"] is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Configure an accounts payable account before receiving purchases",
            )
        if tax_total > 0 and mapping["input_tax_account_id"] is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Configure an input tax account before receiving taxable purchases",
            )

        if mapping["inventory_account_id"] == mapping["accounts_payable_account_id"]:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Inventory and accounts payable must use different accounts",
            )
        if (
            tax_total > 0
            and mapping["input_tax_account_id"] in {
                mapping["inventory_account_id"],
                mapping["accounts_payable_account_id"],
            }
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Input tax must use a separate account from inventory and payables",
            )

        account_expectations = {
            mapping["inventory_account_id"]: "asset",
            mapping["accounts_payable_account_id"]: "liability",
        }
        if tax_total > 0:
            account_expectations[mapping["input_tax_account_id"]] = "asset"
        account_ids = list(account_expectations)
        account_result = await db.execute(
            text("""
                SELECT id, account_class, is_active, is_postable
                  FROM chart_of_accounts
                 WHERE organization_id = :organization_id
                   AND id = ANY(:account_ids)
                 FOR UPDATE
            """),
            {"organization_id": organization_id, "account_ids": account_ids},
        )
        accounts = {row["id"]: dict(row) for row in account_result.mappings().all()}
        if set(accounts) != set(account_ids):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "A purchase accounting account is missing or belongs "
                    "to another organisation"
                ),
            )
        for account_id, expected_class in account_expectations.items():
            account = accounts[account_id]
            if (
                account["account_class"] != expected_class
                or not account["is_active"]
                or not account["is_postable"]
            ):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="A purchase accounting account is not active and postable",
                )

        period_result = await db.execute(
            text("""
                SELECT id
                  FROM accounting_periods
                 WHERE organization_id = :organization_id
                   AND status = 'open'
                   AND CURRENT_DATE BETWEEN starts_on AND ends_on
                 ORDER BY starts_on DESC
                 LIMIT 1
                 FOR SHARE
            """),
            {"organization_id": organization_id},
        )
        period_id = period_result.scalar_one_or_none()
        if period_id is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An open accounting period is required to post a purchase receipt",
            )

        sequence_result = await db.execute(
            text("""
                UPDATE branches
                   SET next_purchase_receipt_number = next_purchase_receipt_number + 1,
                       next_journal_entry_number = next_journal_entry_number + 1
                 WHERE id = :branch_id
                   AND organization_id = :organization_id
                RETURNING code,
                          next_purchase_receipt_number - 1 AS receipt_sequence,
                          next_journal_entry_number - 1 AS journal_sequence
            """),
            {"branch_id": purchase["branch_id"], "organization_id": organization_id},
        )
        branch = sequence_result.mappings().first()
        if branch is None:
            raise HTTPException(status_code=404, detail="Purchase branch not found")

        receipt_id = uuid4()
        journal_entry_id = uuid4()
        receipt_number = (
            f"PR-{branch['code']}-{int(branch['receipt_sequence']):08d}"
        )
        journal_number = f"JRN-{branch['code']}-{int(branch['journal_sequence']):08d}"

        await db.execute(
            text("""
                INSERT INTO journal_entries (
                    id, organization_id, branch_id, accounting_period_id, entry_number,
                    entry_date, source_type, source_id, description, currency_code,
                    status, created_by
                )
                VALUES (
                    :id, :organization_id, :branch_id, :period_id, :entry_number,
                    CURRENT_DATE, 'purchase_receipt', :source_id, :description, 'DZD',
                    'draft', :created_by
                )
            """),
            {
                "id": journal_entry_id,
                "organization_id": organization_id,
                "branch_id": purchase["branch_id"],
                "period_id": period_id,
                "entry_number": journal_number,
                "source_id": receipt_id,
                "description": f"Purchase receipt {receipt_number}",
                "created_by": principal.user_id,
            },
        )

        journal_lines = [
            (mapping["inventory_account_id"], subtotal, Decimal("0"), "Inventory received"),
        ]
        if tax_total > 0:
            journal_lines.append((
                mapping["input_tax_account_id"],
                tax_total,
                Decimal("0"),
                "Deductible input tax",
            ))
        journal_lines.append((
            mapping["accounts_payable_account_id"],
            Decimal("0"),
            total_amount,
            "Supplier payable",
        ))

        for line_number, (account_id, debit, credit, memo) in enumerate(
            journal_lines, start=1
        ):
            await db.execute(
                text("""
                    INSERT INTO journal_lines (
                        organization_id, journal_entry_id, account_id, line_number,
                        memo, debit, credit
                    )
                    VALUES (
                        :organization_id, :journal_entry_id, :account_id, :line_number,
                        :memo, :debit, :credit
                    )
                """),
                {
                    "organization_id": organization_id,
                    "journal_entry_id": journal_entry_id,
                    "account_id": account_id,
                    "line_number": line_number,
                    "memo": memo,
                    "debit": debit,
                    "credit": credit,
                },
            )

        await db.execute(
            text("""
                INSERT INTO purchase_receipts (
                    id, organization_id, purchase_id, branch_id, warehouse_id,
                    receipt_number, supplier_delivery_note, idempotency_key,
                    request_fingerprint, subtotal, tax_total, total_amount,
                    journal_entry_id, received_by
                )
                VALUES (
                    :id, :organization_id, :purchase_id, :branch_id, :warehouse_id,
                    :receipt_number, :supplier_delivery_note, :idempotency_key,
                    :request_fingerprint, :subtotal, :tax_total, :total_amount,
                    :journal_entry_id, :received_by
                )
            """),
            {
                "id": receipt_id,
                "organization_id": organization_id,
                "purchase_id": purchase_id,
                "branch_id": purchase["branch_id"],
                "warehouse_id": payload.warehouse_id,
                "receipt_number": receipt_number,
                "supplier_delivery_note": payload.supplier_delivery_note,
                "idempotency_key": idempotency_key,
                "request_fingerprint": fingerprint,
                "subtotal": subtotal,
                "tax_total": tax_total,
                "total_amount": total_amount,
                "journal_entry_id": journal_entry_id,
                "received_by": principal.user_id,
            },
        )

        for line in receipt_lines:
            receipt_item_id = uuid4()
            await db.execute(
                text("""
                    INSERT INTO purchase_receipt_items (
                        id, organization_id, receipt_id, purchase_id, purchase_item_id,
                        product_id, quantity_received, unit_cost, subtotal, tax_amount,
                        total_amount
                    )
                    VALUES (
                        :id, :organization_id, :receipt_id, :purchase_id, :purchase_item_id,
                        :product_id, :quantity_received, :unit_cost, :subtotal, :tax_amount,
                        :total_amount
                    )
                """),
                {
                    "id": receipt_item_id,
                    "organization_id": organization_id,
                    "receipt_id": receipt_id,
                    "purchase_id": purchase_id,
                    **line,
                },
            )
            item_id = line["purchase_item_id"]
            await db.execute(
                text("""
                    UPDATE purchase_items
                       SET quantity_received = quantity_received + :quantity_received
                     WHERE id = :purchase_item_id
                       AND purchase_id = :purchase_id
                       AND organization_id = :organization_id
                """),
                {
                    "quantity_received": line["quantity_received"],
                    "purchase_item_id": item_id,
                    "purchase_id": purchase_id,
                    "organization_id": organization_id,
                },
            )
            balance_result = await db.execute(
                text("""
                    SELECT COALESCE(SUM(quantity_delta), 0)
                      FROM inventory_movements
                     WHERE organization_id = :organization_id
                       AND product_id = :product_id
                       AND warehouse_id = :warehouse_id
                """),
                {
                    "organization_id": organization_id,
                    "product_id": line["product_id"],
                    "warehouse_id": payload.warehouse_id,
                },
            )
            balance_after = Decimal(balance_result.scalar_one()) + line["quantity_received"]
            await db.execute(
                text("""
                    INSERT INTO inventory_movements (
                        id, organization_id, product_id, warehouse_id, movement_type,
                        quantity_delta, unit_cost, source_type, source_id, idempotency_key,
                        created_by, reason, balance_after
                    )
                    VALUES (
                        :id, :organization_id, :product_id, :warehouse_id, 'purchase_receipt',
                        :quantity_delta, :unit_cost, 'purchase_receipt', :source_id,
                        :idempotency_key, :created_by, :reason, :balance_after
                    )
                """),
                {
                    "id": uuid4(),
                    "organization_id": organization_id,
                    "product_id": line["product_id"],
                    "warehouse_id": payload.warehouse_id,
                    "quantity_delta": line["quantity_received"],
                    "unit_cost": line["unit_cost"],
                    "source_id": receipt_id,
                    "idempotency_key": f"purchase-receipt:{receipt_id}:{item_id}",
                    "created_by": principal.user_id,
                    "reason": payload.supplier_delivery_note or "Supplier purchase receipt",
                    "balance_after": balance_after,
                },
            )

        all_received = all(
            Decimal(row["quantity_received"])
            + receive_quantities.get(row["id"], Decimal("0"))
            >= Decimal(row["quantity_ordered"])
            for row in all_locked_items
        )
        await db.execute(
            text("""
                UPDATE purchases
                   SET status = :status,
                       received_at = CASE WHEN :all_received THEN now() ELSE received_at END
                 WHERE id = :purchase_id
                   AND organization_id = :organization_id
            """),
            {
                "status": "received" if all_received else "part_received",
                "all_received": all_received,
                "purchase_id": purchase_id,
                "organization_id": organization_id,
            },
        )
        await db.execute(
            text("""
                UPDATE journal_entries
                   SET status = 'posted', posted_by = :posted_by, posted_at = now()
                 WHERE id = :journal_entry_id
                   AND organization_id = :organization_id
            """),
            {
                "posted_by": principal.user_id,
                "journal_entry_id": journal_entry_id,
                "organization_id": organization_id,
            },
        )
        await _write_purchase_event(
            db,
            principal,
            "purchase_receipt",
            receipt_id,
            "PurchaseReceiptPosted",
            {
                "purchase_id": str(purchase_id),
                "receipt_number": receipt_number,
                "warehouse_id": str(payload.warehouse_id),
                "journal_entry_id": str(journal_entry_id),
                "subtotal": str(subtotal),
                "tax_total": str(tax_total),
                "total_amount": str(total_amount),
            },
        )
        await db.commit()
    except HTTPException:
        await db.rollback()
        raise
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Purchase receipt conflicts with a reference or idempotency key",
        ) from exc

    return await _receipt_detail(db, organization_id, receipt_id)
