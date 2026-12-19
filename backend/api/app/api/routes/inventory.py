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
from app.schemas.inventory import (
    InventoryAdjustmentRequest,
    InventoryBalanceResponse,
    InventoryMovementResponse,
    WarehouseCreateRequest,
    WarehouseResponse,
)

router = APIRouter(prefix="/inventory", tags=["inventory"])
DbSession = Annotated[AsyncSession, Depends(get_db)]
IdempotencyHeader = Annotated[
    str,
    Header(alias="Idempotency-Key", min_length=8, max_length=128),
]


async def _stock_balance(
    db: AsyncSession,
    organization_id: UUID,
    product_id: UUID,
    warehouse_id: UUID,
) -> Decimal:
    result = await db.execute(
        text("""
            SELECT COALESCE(SUM(quantity_delta), 0)
              FROM inventory_movements
             WHERE organization_id = :organization_id
               AND product_id = :product_id
               AND warehouse_id = :warehouse_id
        """),
        {
            "organization_id": organization_id,
            "product_id": product_id,
            "warehouse_id": warehouse_id,
        },
    )
    return Decimal(result.scalar_one()).quantize(Decimal("0.001"))


async def _average_unit_cost(
    db: AsyncSession,
    organization_id: UUID,
    product_id: UUID,
    warehouse_id: UUID,
) -> Decimal | None:
    result = await db.execute(
        text("""
            SELECT
                CASE
                    WHEN SUM(quantity_delta) > 0
                    THEN SUM(quantity_delta * COALESCE(unit_cost, 0))
                         / SUM(quantity_delta)
                    ELSE NULL
                END AS average_unit_cost
              FROM inventory_movements
             WHERE organization_id = :organization_id
               AND product_id = :product_id
               AND warehouse_id = :warehouse_id
        """),
        {
            "organization_id": organization_id,
            "product_id": product_id,
            "warehouse_id": warehouse_id,
        },
    )
    value = result.scalar_one_or_none()
    return Decimal(value).quantize(Decimal("0.0001")) if value is not None else None


def _movement_response(row: dict) -> InventoryMovementResponse:
    after = row.get("balance_after")
    delta = row["quantity_delta"]
    return InventoryMovementResponse(
        id=row["id"],
        product_id=row["product_id"],
        warehouse_id=row["warehouse_id"],
        movement_type=row["movement_type"],
        quantity_delta=delta,
        unit_cost=row["unit_cost"],
        source_type=row["source_type"],
        source_id=row["source_id"],
        reason=row.get("reason"),
        occurred_at=row["occurred_at"],
        balance_before=(Decimal(after) - Decimal(delta)) if after is not None else None,
        balance_after=after,
    )


async def _write_inventory_event(
    db: AsyncSession,
    principal: Principal,
    aggregate_id: UUID,
    event_type: str,
    metadata: dict,
) -> None:
    await db.execute(
        text("""
            INSERT INTO audit_events
                (organization_id, actor_user_id, action, subject_type, subject_id, metadata)
            VALUES
                (:organization_id, :actor_user_id, :action, 'inventory_movement', :subject_id,
                 CAST(:metadata AS jsonb))
        """),
        {
            "organization_id": principal.organization_id,
            "actor_user_id": principal.user_id,
            "action": event_type.lower(),
            "subject_id": aggregate_id,
            "metadata": json.dumps(metadata),
        },
    )
    await db.execute(
        text("""
            INSERT INTO outbox_events
                (organization_id, aggregate_type, aggregate_id, event_type, payload)
            VALUES
                (:organization_id, 'inventory_movement', :aggregate_id, :event_type,
                 CAST(:payload AS jsonb))
        """),
        {
            "organization_id": principal.organization_id,
            "aggregate_id": aggregate_id,
            "event_type": event_type,
            "payload": json.dumps({
                "organization_id": str(principal.organization_id),
                "inventory_movement_id": str(aggregate_id),
                **metadata,
            }),
        },
    )


@router.get(
    "/warehouses",
    response_model=list[WarehouseResponse],
    summary="List organisation warehouses",
)
async def list_warehouses(
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("inventory:read"))],
):
    result = await db.execute(
        text("""
            SELECT id, branch_id, code, name, is_active, created_at
              FROM warehouses
             WHERE organization_id = :organization_id
             ORDER BY code ASC
        """),
        {"organization_id": principal.organization_id},
    )
    return [WarehouseResponse(**dict(row)) for row in result.mappings().all()]


@router.post(
    "/warehouses",
    response_model=WarehouseResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a warehouse",
)
async def create_warehouse(
    payload: WarehouseCreateRequest,
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("inventory:write"))],
):
    warehouse_id = uuid4()
    try:
        result = await db.execute(
            text("""
                INSERT INTO warehouses (id, organization_id, branch_id, code, name)
                VALUES (:id, :organization_id, :branch_id, :code, :name)
                RETURNING id, branch_id, code, name, is_active, created_at
            """),
            {
                "id": warehouse_id,
                "organization_id": principal.organization_id,
                "branch_id": payload.branch_id,
                "code": payload.code.upper(),
                "name": payload.name,
            },
        )
        row = result.mappings().one()
        await db.execute(
            text("""
                INSERT INTO audit_events
                    (organization_id, actor_user_id, action, subject_type, subject_id, metadata)
                VALUES
                    (:organization_id, :actor_user_id, 'warehouse.created', 'warehouse',
                     :subject_id, CAST(:metadata AS jsonb))
            """),
            {
                "organization_id": principal.organization_id,
                "actor_user_id": principal.user_id,
                "subject_id": warehouse_id,
                "metadata": json.dumps({"code": payload.code.upper()}),
            },
        )
        await db.execute(
            text("""
                INSERT INTO outbox_events
                    (organization_id, aggregate_type, aggregate_id, event_type, payload)
                VALUES
                    (:organization_id, 'warehouse', :aggregate_id, 'WarehouseCreated',
                     CAST(:payload AS jsonb))
            """),
            {
                "organization_id": principal.organization_id,
                "aggregate_id": warehouse_id,
                "payload": json.dumps({
                    "warehouse_id": str(warehouse_id),
                    "organization_id": str(principal.organization_id),
                    "branch_id": str(payload.branch_id),
                }),
            },
        )
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Warehouse code or branch conflicts with existing organisation data",
        ) from exc
    return WarehouseResponse(**dict(row))


@router.get(
    "/balances",
    response_model=list[InventoryBalanceResponse],
    summary="List current stock balances",
)
async def list_inventory_balances(
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("inventory:read"))],
    warehouse_id: UUID | None = None,
    search: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=100, ge=1, le=500),
):
    filters = ["balance.organization_id = :organization_id"]
    params: dict[str, object] = {
        "organization_id": principal.organization_id,
        "limit": limit,
    }
    if warehouse_id is not None:
        filters.append("balance.warehouse_id = :warehouse_id")
        params["warehouse_id"] = warehouse_id
    if search and search.strip():
        filters.append(
            "(product.name ILIKE :search OR product.sku ILIKE :search "
            "OR product.barcode ILIKE :search)"
        )
        params["search"] = f"%{search.strip()}%"

    result = await db.execute(
        text(f"""
            SELECT balance.organization_id, balance.warehouse_id,
                   warehouse.code AS warehouse_code, warehouse.name AS warehouse_name,
                   balance.product_id, product.sku, product.barcode, product.name AS product_name,
                   product.unit_code, balance.quantity_on_hand
              FROM inventory_balances AS balance
              JOIN products AS product
                ON product.id = balance.product_id
               AND product.organization_id = balance.organization_id
              JOIN warehouses AS warehouse
                ON warehouse.id = balance.warehouse_id
               AND warehouse.organization_id = balance.organization_id
             WHERE {" AND ".join(filters)}
             ORDER BY warehouse.code, product.name, product.id
             LIMIT :limit
        """),
        params,
    )
    return [InventoryBalanceResponse(**dict(row)) for row in result.mappings().all()]


@router.get(
    "/movements",
    response_model=list[InventoryMovementResponse],
    summary="Read immutable inventory movements",
)
async def list_inventory_movements(
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("inventory:read"))],
    product_id: UUID | None = None,
    warehouse_id: UUID | None = None,
    limit: int = Query(default=100, ge=1, le=500),
):
    filters = ["organization_id = :organization_id"]
    params: dict[str, object] = {
        "organization_id": principal.organization_id,
        "limit": limit,
    }
    if product_id is not None:
        filters.append("product_id = :product_id")
        params["product_id"] = product_id
    if warehouse_id is not None:
        filters.append("warehouse_id = :warehouse_id")
        params["warehouse_id"] = warehouse_id

    result = await db.execute(
        text(f"""
            SELECT id, product_id, warehouse_id, movement_type, quantity_delta,
                   unit_cost, source_type, source_id, reason, balance_after, occurred_at
              FROM inventory_movements
             WHERE {" AND ".join(filters)}
             ORDER BY occurred_at DESC, id DESC
             LIMIT :limit
        """),
        params,
    )
    return [_movement_response(dict(row)) for row in result.mappings().all()]


@router.post(
    "/adjustments",
    response_model=InventoryMovementResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record an auditable stock count adjustment",
)
async def create_inventory_adjustment(
    payload: InventoryAdjustmentRequest,
    idempotency_key: IdempotencyHeader,
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("inventory:write"))],
):
    organisation_id = principal.organization_id

    async def find_existing():
        result = await db.execute(
            text("""
                SELECT id, product_id, warehouse_id, movement_type, quantity_delta,
                       unit_cost, source_type, source_id, reason, balance_after, occurred_at
                  FROM inventory_movements
                 WHERE organization_id = :organization_id
                   AND idempotency_key = :idempotency_key
            """),
            {
                "organization_id": organisation_id,
                "idempotency_key": idempotency_key,
            },
        )
        return result.mappings().first()

    existing = await find_existing()
    if existing is not None:
        if (
            existing["product_id"] != payload.product_id
            or existing["warehouse_id"] != payload.warehouse_id
            or existing["quantity_delta"] != payload.quantity_delta
            or existing["reason"] != payload.reason
            or (
                payload.unit_cost is not None
                and existing["unit_cost"] != payload.unit_cost
            )
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Idempotency key was already used with a different stock adjustment",
            )
        return _movement_response(dict(existing))

    product_result = await db.execute(
        text("""
            SELECT id, cost_price
              FROM products
             WHERE id = :product_id
               AND organization_id = :organization_id
               AND is_active = TRUE
             FOR UPDATE
        """),
        {"product_id": payload.product_id, "organization_id": organisation_id},
    )
    product_row = product_result.mappings().first()
    if product_row is None:
        raise HTTPException(status_code=404, detail="Active product not found")

    warehouse_result = await db.execute(
        text("""
            SELECT id
              FROM warehouses
             WHERE id = :warehouse_id
               AND organization_id = :organization_id
               AND is_active = TRUE
             FOR UPDATE
        """),
        {"warehouse_id": payload.warehouse_id, "organization_id": organisation_id},
    )
    if warehouse_result.first() is None:
        raise HTTPException(status_code=404, detail="Active warehouse not found")

    # Recheck after locking the product so concurrent retries are idempotent.
    existing = await find_existing()
    if existing is not None:
        if (
            existing["product_id"] != payload.product_id
            or existing["warehouse_id"] != payload.warehouse_id
            or existing["quantity_delta"] != payload.quantity_delta
            or existing["reason"] != payload.reason
            or (
                payload.unit_cost is not None
                and existing["unit_cost"] != payload.unit_cost
            )
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Idempotency key was already used with a different stock adjustment",
            )
        return _movement_response(dict(existing))

    policy_result = await db.execute(
        text("""
            SELECT allow_negative_stock
              FROM organizations
             WHERE id = :organization_id
        """),
        {"organization_id": organisation_id},
    )
    policy = policy_result.scalar_one()
    balance_before = await _stock_balance(
        db, organisation_id, payload.product_id, payload.warehouse_id
    )
    balance_after = balance_before + payload.quantity_delta
    unit_cost = payload.unit_cost
    if unit_cost is None:
        if payload.quantity_delta < 0:
            unit_cost = await _average_unit_cost(
                db, organisation_id, payload.product_id, payload.warehouse_id
            )
        if unit_cost is None and product_row["cost_price"] is not None:
            unit_cost = Decimal(product_row["cost_price"]).quantize(Decimal("0.0001"))
    if unit_cost is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A unit cost is required when no product cost or stock cost basis exists",
        )
    if balance_after < 0 and not policy:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The adjustment would make stock negative",
        )

    movement_id = uuid4()
    try:
        result = await db.execute(
            text("""
                INSERT INTO inventory_movements (
                    id, organization_id, product_id, warehouse_id, movement_type,
                    quantity_delta, unit_cost, source_type, source_id, idempotency_key,
                    created_by, reason, balance_after
                )
                VALUES (
                    :id, :organization_id, :product_id, :warehouse_id, 'count_adjustment',
                    :quantity_delta, :unit_cost, 'manual_adjustment', :source_id, :idempotency_key,
                    :created_by, :reason, :balance_after
                )
                RETURNING id, product_id, warehouse_id, movement_type, quantity_delta,
                          unit_cost, source_type, source_id, reason, balance_after, occurred_at
            """),
            {
                "id": movement_id,
                "organization_id": organisation_id,
                "product_id": payload.product_id,
                "warehouse_id": payload.warehouse_id,
                "quantity_delta": payload.quantity_delta,
                "unit_cost": unit_cost,
                "source_id": movement_id,
                "idempotency_key": idempotency_key,
                "created_by": principal.user_id,
                "reason": payload.reason,
                "balance_after": balance_after,
            },
        )
        row = result.mappings().one()
        await _write_inventory_event(
            db,
            principal,
            movement_id,
            "StockAdjustmentCreated",
            {
                "product_id": str(payload.product_id),
                "warehouse_id": str(payload.warehouse_id),
                "quantity_delta": str(payload.quantity_delta),
                "balance_after": str(balance_after),
                "reason": payload.reason,
            },
        )
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Stock adjustment conflicts with an existing idempotency key or reference",
        ) from exc

    return _movement_response({
        **dict(row),
        "balance_before": balance_before,
    })
