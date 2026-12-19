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
from app.api.routes.inventory import _average_unit_cost, _stock_balance
from app.core.database import get_db
from app.schemas.stock_transfers import (
    StockTransferCreateRequest,
    StockTransferItemResponse,
    StockTransferResponse,
    StockTransferSummaryResponse,
)

router = APIRouter(prefix="/inventory/transfers", tags=["stock-transfers"])
DbSession = Annotated[AsyncSession, Depends(get_db)]
IdempotencyHeader = Annotated[
    str,
    Header(alias="Idempotency-Key", min_length=8, max_length=128),
]


def _fingerprint(payload: StockTransferCreateRequest) -> str:
    data = {
        "source_warehouse_id": str(payload.source_warehouse_id),
        "destination_warehouse_id": str(payload.destination_warehouse_id),
        "note": payload.note,
        "items": [
            {"product_id": str(item.product_id), "quantity": str(item.quantity)}
            for item in sorted(payload.items, key=lambda item: str(item.product_id))
        ],
    }
    encoded = json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


async def _lock_idempotency(
    db: AsyncSession,
    organization_id: UUID,
    key: str,
) -> None:
    await db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:lock_key, 0))"),
        {"lock_key": f"{organization_id}:{key}"},
    )


async def _write_transfer_event(
    db: AsyncSession,
    principal: Principal,
    transfer_id: UUID,
    transfer_reference: str,
    source_warehouse_id: UUID,
    destination_warehouse_id: UUID,
    item_count: int,
) -> None:
    metadata = {
        "organization_id": str(principal.organization_id),
        "stock_transfer_id": str(transfer_id),
        "transfer_reference": transfer_reference,
        "source_warehouse_id": str(source_warehouse_id),
        "destination_warehouse_id": str(destination_warehouse_id),
        "item_count": item_count,
    }
    await db.execute(
        text("""
            INSERT INTO audit_events (
                organization_id, actor_user_id, action, subject_type, subject_id, metadata
            )
            VALUES (
                :organization_id, :actor_user_id, 'stocktransfer.completed',
                'stock_transfer', :subject_id, CAST(:metadata AS jsonb)
            )
        """),
        {
            "organization_id": principal.organization_id,
            "actor_user_id": principal.user_id,
            "subject_id": transfer_id,
            "metadata": json.dumps(metadata),
        },
    )
    await db.execute(
        text("""
            INSERT INTO outbox_events (
                organization_id, aggregate_type, aggregate_id, event_type, payload
            )
            VALUES (
                :organization_id, 'stock_transfer', :aggregate_id,
                'StockTransferCompleted', CAST(:payload AS jsonb)
            )
        """),
        {
            "organization_id": principal.organization_id,
            "aggregate_id": transfer_id,
            "payload": json.dumps(metadata),
        },
    )


async def _transfer_detail(
    db: AsyncSession,
    organization_id: UUID,
    transfer_id: UUID,
) -> StockTransferResponse:
    result = await db.execute(
        text("""
            SELECT transfer.id, transfer.transfer_reference,
                   transfer.source_branch_id,
                   source_branch.code AS source_branch_code,
                   source_branch.name AS source_branch_name,
                   transfer.destination_branch_id,
                   destination_branch.code AS destination_branch_code,
                   destination_branch.name AS destination_branch_name,
                   transfer.source_warehouse_id,
                   source_warehouse.code AS source_warehouse_code,
                   source_warehouse.name AS source_warehouse_name,
                   transfer.destination_warehouse_id,
                   destination_warehouse.code AS destination_warehouse_code,
                   destination_warehouse.name AS destination_warehouse_name,
                   transfer.status, transfer.note, transfer.created_by,
                   transfer.completed_at
              FROM stock_transfers AS transfer
              JOIN branches AS source_branch
                ON source_branch.id = transfer.source_branch_id
               AND source_branch.organization_id = transfer.organization_id
              JOIN branches AS destination_branch
                ON destination_branch.id = transfer.destination_branch_id
               AND destination_branch.organization_id = transfer.organization_id
              JOIN warehouses AS source_warehouse
                ON source_warehouse.id = transfer.source_warehouse_id
               AND source_warehouse.organization_id = transfer.organization_id
              JOIN warehouses AS destination_warehouse
                ON destination_warehouse.id = transfer.destination_warehouse_id
               AND destination_warehouse.organization_id = transfer.organization_id
             WHERE transfer.id = :transfer_id
               AND transfer.organization_id = :organization_id
        """),
        {"transfer_id": transfer_id, "organization_id": organization_id},
    )
    header = result.mappings().first()
    if header is None:
        raise HTTPException(status_code=404, detail="Stock transfer not found")

    item_result = await db.execute(
        text("""
            SELECT item.id, item.product_id, product.sku,
                   product.name AS product_name, product.unit_code,
                   item.quantity, item.unit_cost, item.source_balance_after,
                   item.destination_balance_after
              FROM stock_transfer_items AS item
              JOIN products AS product
                ON product.id = item.product_id
               AND product.organization_id = item.organization_id
             WHERE item.transfer_id = :transfer_id
               AND item.organization_id = :organization_id
             ORDER BY product.name, item.product_id
        """),
        {"transfer_id": transfer_id, "organization_id": organization_id},
    )
    return StockTransferResponse(
        **dict(header),
        items=[
            StockTransferItemResponse(**dict(row))
            for row in item_result.mappings().all()
        ],
    )


@router.get(
    "",
    response_model=list[StockTransferSummaryResponse],
    summary="List completed stock transfers",
)
async def list_stock_transfers(
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("inventory:read"))],
    limit: int = Query(default=100, ge=1, le=500),
):
    result = await db.execute(
        text("""
            SELECT transfer.id, transfer.transfer_reference,
                   source_branch.code AS source_branch_code,
                   source_branch.name AS source_branch_name,
                   destination_branch.code AS destination_branch_code,
                   destination_branch.name AS destination_branch_name,
                   source_warehouse.code AS source_warehouse_code,
                   source_warehouse.name AS source_warehouse_name,
                   destination_warehouse.code AS destination_warehouse_code,
                   destination_warehouse.name AS destination_warehouse_name,
                   transfer.status, transfer.note, transfer.completed_at,
                   COUNT(item.id)::INTEGER AS item_count
              FROM stock_transfers AS transfer
              JOIN branches AS source_branch
                ON source_branch.id = transfer.source_branch_id
               AND source_branch.organization_id = transfer.organization_id
              JOIN branches AS destination_branch
                ON destination_branch.id = transfer.destination_branch_id
               AND destination_branch.organization_id = transfer.organization_id
              JOIN warehouses AS source_warehouse
                ON source_warehouse.id = transfer.source_warehouse_id
               AND source_warehouse.organization_id = transfer.organization_id
              JOIN warehouses AS destination_warehouse
                ON destination_warehouse.id = transfer.destination_warehouse_id
               AND destination_warehouse.organization_id = transfer.organization_id
              LEFT JOIN stock_transfer_items AS item
                ON item.transfer_id = transfer.id
               AND item.organization_id = transfer.organization_id
             WHERE transfer.organization_id = :organization_id
             GROUP BY transfer.id, source_branch.code, source_branch.name,
                      destination_branch.code, destination_branch.name,
                      source_warehouse.code, source_warehouse.name,
                      destination_warehouse.code, destination_warehouse.name
             ORDER BY transfer.completed_at DESC, transfer.id DESC
             LIMIT :limit
        """),
        {"organization_id": principal.organization_id, "limit": limit},
    )
    return [
        StockTransferSummaryResponse(**dict(row))
        for row in result.mappings().all()
    ]


@router.get(
    "/{transfer_id}",
    response_model=StockTransferResponse,
    summary="Read a completed stock transfer",
)
async def get_stock_transfer(
    transfer_id: UUID,
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("inventory:read"))],
):
    return await _transfer_detail(db, principal.organization_id, transfer_id)


@router.post(
    "",
    response_model=StockTransferResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Transfer available stock between organisation warehouses",
)
async def create_stock_transfer(
    payload: StockTransferCreateRequest,
    idempotency_key: IdempotencyHeader,
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("inventory:write"))],
):
    organization_id = principal.organization_id
    fingerprint = _fingerprint(payload)
    await _lock_idempotency(db, organization_id, idempotency_key)

    existing_result = await db.execute(
        text("""
            SELECT id, request_fingerprint
              FROM stock_transfers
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
                detail="Idempotency key was already used for a different stock transfer",
            )
        return await _transfer_detail(db, organization_id, existing["id"])

    try:
        product_ids = sorted(
            {item.product_id for item in payload.items},
            key=str,
        )
        product_result = await db.execute(
            text("""
                SELECT id, cost_price
                  FROM products
                 WHERE organization_id = :organization_id
                   AND id = ANY(:product_ids)
                   AND is_active = TRUE
                 ORDER BY id
                 FOR UPDATE
            """),
            {"organization_id": organization_id, "product_ids": product_ids},
        )
        product_rows = product_result.mappings().all()
        products = {row["id"]: dict(row) for row in product_rows}
        if set(products) != set(product_ids):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="One or more active transfer products were not found",
            )

        warehouse_ids = sorted(
            [payload.source_warehouse_id, payload.destination_warehouse_id],
            key=str,
        )
        warehouse_result = await db.execute(
            text("""
                SELECT id, branch_id, code, name
                  FROM warehouses
                 WHERE organization_id = :organization_id
                   AND id = ANY(:warehouse_ids)
                   AND is_active = TRUE
                 ORDER BY id
                 FOR UPDATE
            """),
            {"organization_id": organization_id, "warehouse_ids": warehouse_ids},
        )
        warehouse_rows = warehouse_result.mappings().all()
        warehouses = {row["id"]: dict(row) for row in warehouse_rows}
        if set(warehouses) != set(warehouse_ids):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Both source and destination warehouses must be active",
            )

        source = warehouses[payload.source_warehouse_id]
        destination = warehouses[payload.destination_warehouse_id]
        transfer_id = uuid4()
        transfer_reference = f"TRF-{transfer_id.hex[:12].upper()}"

        prepared_items: list[dict] = []
        for line in sorted(payload.items, key=lambda item: str(item.product_id)):
            source_balance = await _stock_balance(
                db,
                organization_id,
                line.product_id,
                payload.source_warehouse_id,
            )
            destination_balance = await _stock_balance(
                db,
                organization_id,
                line.product_id,
                payload.destination_warehouse_id,
            )
            if line.quantity > source_balance:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        f"Insufficient stock for product {line.product_id}: "
                        f"available {source_balance}, requested {line.quantity}"
                    ),
                )

            unit_cost = await _average_unit_cost(
                db,
                organization_id,
                line.product_id,
                payload.source_warehouse_id,
            )
            if unit_cost is None and products[line.product_id]["cost_price"] is not None:
                unit_cost = Decimal(products[line.product_id]["cost_price"]).quantize(
                    Decimal("0.0001")
                )
            if unit_cost is None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="A cost basis is required before transferring this product",
                )

            prepared_items.append({
                "product_id": line.product_id,
                "quantity": line.quantity,
                "unit_cost": unit_cost,
                "source_balance_after": source_balance - line.quantity,
                "destination_balance_after": destination_balance + line.quantity,
            })

        await db.execute(
            text("""
                INSERT INTO stock_transfers (
                    id, organization_id, transfer_reference,
                    source_branch_id, destination_branch_id,
                    source_warehouse_id, destination_warehouse_id,
                    status, note, idempotency_key, request_fingerprint, created_by
                )
                VALUES (
                    :id, :organization_id, :transfer_reference,
                    :source_branch_id, :destination_branch_id,
                    :source_warehouse_id, :destination_warehouse_id,
                    'completed', :note, :idempotency_key, :request_fingerprint, :created_by
                )
            """),
            {
                "id": transfer_id,
                "organization_id": organization_id,
                "transfer_reference": transfer_reference,
                "source_branch_id": source["branch_id"],
                "destination_branch_id": destination["branch_id"],
                "source_warehouse_id": payload.source_warehouse_id,
                "destination_warehouse_id": payload.destination_warehouse_id,
                "note": payload.note,
                "idempotency_key": idempotency_key,
                "request_fingerprint": fingerprint,
                "created_by": principal.user_id,
            },
        )

        for item in prepared_items:
            product_id = item["product_id"]
            await db.execute(
                text("""
                    INSERT INTO stock_transfer_items (
                        organization_id, transfer_id, product_id, quantity, unit_cost,
                        source_balance_after, destination_balance_after
                    )
                    VALUES (
                        :organization_id, :transfer_id, :product_id, :quantity, :unit_cost,
                        :source_balance_after, :destination_balance_after
                    )
                """),
                {
                    "organization_id": organization_id,
                    "transfer_id": transfer_id,
                    **item,
                },
            )

            movement_values = [
                {
                    "warehouse_id": payload.source_warehouse_id,
                    "movement_type": "transfer_out",
                    "quantity_delta": -item["quantity"],
                    "balance_after": item["source_balance_after"],
                    "direction": "out",
                },
                {
                    "warehouse_id": payload.destination_warehouse_id,
                    "movement_type": "transfer_in",
                    "quantity_delta": item["quantity"],
                    "balance_after": item["destination_balance_after"],
                    "direction": "in",
                },
            ]
            for movement in movement_values:
                movement_id = uuid4()
                await db.execute(
                    text("""
                        INSERT INTO inventory_movements (
                            id, organization_id, product_id, warehouse_id, movement_type,
                            quantity_delta, unit_cost, source_type, source_id, idempotency_key,
                            created_by, reason, balance_after
                        )
                        VALUES (
                            :id, :organization_id, :product_id, :warehouse_id, :movement_type,
                            :quantity_delta, :unit_cost, 'stock_transfer', :source_id,
                            :idempotency_key, :created_by, :reason, :balance_after
                        )
                    """),
                    {
                        "id": movement_id,
                        "organization_id": organization_id,
                        "product_id": product_id,
                        "warehouse_id": movement["warehouse_id"],
                        "movement_type": movement["movement_type"],
                        "quantity_delta": movement["quantity_delta"],
                        "unit_cost": item["unit_cost"],
                        "source_id": transfer_id,
                        "idempotency_key": (
                            f"stock-transfer:{transfer_id}:{product_id}:{movement['direction']}"
                        ),
                        "created_by": principal.user_id,
                        "reason": payload.note or f"Stock transfer {transfer_reference}",
                        "balance_after": movement["balance_after"],
                    },
                )

        await _write_transfer_event(
            db,
            principal,
            transfer_id,
            transfer_reference,
            payload.source_warehouse_id,
            payload.destination_warehouse_id,
            len(prepared_items),
        )
        await db.commit()
    except HTTPException:
        await db.rollback()
        raise
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Stock transfer conflicts with an existing idempotency key or reference",
        ) from exc

    return await _transfer_detail(db, organization_id, transfer_id)
