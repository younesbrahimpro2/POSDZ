import json
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import Principal, require_permission
from app.core.database import get_db
from app.schemas.products import (
    ProductCreateRequest,
    ProductListResponse,
    ProductPriceHistoryItem,
    ProductResponse,
    ProductUpdateRequest,
)

router = APIRouter(prefix="/products", tags=["products"])
DbSession = Annotated[AsyncSession, Depends(get_db)]


async def _write_product_events(
    db: AsyncSession,
    principal: Principal,
    product_id: UUID,
    event_type: str,
    metadata: dict,
) -> None:
    await db.execute(
        text("""
            INSERT INTO audit_events
                (organization_id, actor_user_id, action, subject_type, subject_id, metadata)
            VALUES
                (:organization_id, :actor_user_id, :action, 'product', :subject_id,
                 CAST(:metadata AS jsonb))
        """),
        {
            "organization_id": principal.organization_id,
            "actor_user_id": principal.user_id,
            "action": f"product.{event_type.lower()}",
            "subject_id": product_id,
            "metadata": json.dumps(metadata),
        },
    )
    await db.execute(
        text("""
            INSERT INTO outbox_events
                (organization_id, aggregate_type, aggregate_id, event_type, payload)
            VALUES
                (:organization_id, 'product', :aggregate_id, :event_type, CAST(:payload AS jsonb))
        """),
        {
            "organization_id": principal.organization_id,
            "aggregate_id": product_id,
            "event_type": event_type,
            "payload": json.dumps({
                "product_id": str(product_id),
                "organization_id": str(principal.organization_id),
                **metadata,
            }),
        },
    )


@router.get("", response_model=ProductListResponse, summary="List organisation products")
async def list_products(
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("catalogue:read"))],
    search: str | None = Query(default=None, max_length=100),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    active_only: bool = True,
):
    filters = ["organization_id = :organization_id"]
    params: dict[str, object] = {
        "organization_id": principal.organization_id,
        "limit": page_size,
        "offset": (page - 1) * page_size,
    }
    if active_only:
        filters.append("is_active = TRUE")
    if search and search.strip():
        filters.append("(name ILIKE :search OR sku ILIKE :search OR barcode ILIKE :search)")
        params["search"] = f"%{search.strip()}%"

    where_clause = " AND ".join(filters)
    count_params = {key: value for key, value in params.items() if key not in {"limit", "offset"}}
    count_result = await db.execute(
        text(f"SELECT count(*) FROM products WHERE {where_clause}"),
        count_params,
    )
    result = await db.execute(
        text(f"""
            SELECT id, sku, barcode, name, description, unit_code, category_id,
                   tax_rule_id, selling_price, cost_price, is_active, created_at, updated_at
              FROM products
             WHERE {where_clause}
             ORDER BY name ASC, id ASC
             LIMIT :limit OFFSET :offset
        """),
        params,
    )
    return ProductListResponse(
        items=[ProductResponse(**dict(row)) for row in result.mappings().all()],
        page=page,
        page_size=page_size,
        total=count_result.scalar_one(),
    )


@router.post(
    "",
    response_model=ProductResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a product",
)
async def create_product(
    payload: ProductCreateRequest,
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("catalogue:write"))],
):
    product_id = uuid4()
    try:
        result = await db.execute(
            text("""
                INSERT INTO products (
                    id, organization_id, category_id, tax_rule_id, sku, barcode, name, description,
                    unit_code, selling_price, cost_price, tax_rule_id
                )
                VALUES (
                    :id, :organization_id, :category_id, :sku, :barcode, :name, :description,
                    :unit_code, :selling_price, :cost_price, :tax_rule_id
                )
                RETURNING id, sku, barcode, name, description, unit_code, category_id,
                          tax_rule_id, selling_price, cost_price, is_active, created_at, updated_at
            """),
            {
                "id": product_id,
                "organization_id": principal.organization_id,
                **payload.model_dump(),
            },
        )
        row = result.mappings().one()
        await _write_product_events(
            db,
            principal,
            product_id,
            "ProductCreated",
            {"sku": payload.sku, "name": payload.name},
        )
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="SKU, barcode or related category/tax reference conflicts with existing data",
        ) from exc

    return ProductResponse(**dict(row))


@router.get("/{product_id}", response_model=ProductResponse, summary="Get a product")
async def get_product(
    product_id: UUID,
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("catalogue:read"))],
):
    result = await db.execute(
        text("""
            SELECT id, sku, barcode, name, description, unit_code, category_id,
                   tax_rule_id, selling_price, cost_price, is_active, created_at, updated_at
              FROM products
             WHERE id = :product_id AND organization_id = :organization_id
        """),
        {"product_id": product_id, "organization_id": principal.organization_id},
    )
    row = result.mappings().first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    return ProductResponse(**dict(row))


@router.patch("/{product_id}", response_model=ProductResponse, summary="Update a product")
async def update_product(
    product_id: UUID,
    payload: ProductUpdateRequest,
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("catalogue:write"))],
):
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No fields supplied",
        )

    allowed_columns = {
        "sku", "barcode", "name", "description", "unit_code", "category_id",
        "tax_rule_id", "selling_price", "cost_price", "is_active",
    }
    if not set(changes).issubset(allowed_columns):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid fields",
        )

    assignments = [f"{column} = :{column}" for column in changes]
    assignments.append("updated_at = now()")
    params: dict[str, object] = {
        **changes,
        "product_id": product_id,
        "organization_id": principal.organization_id,
    }

    try:
        result = await db.execute(
            text(f"""
                UPDATE products
                   SET {", ".join(assignments)}
                 WHERE id = :product_id AND organization_id = :organization_id
                RETURNING id, sku, barcode, name, description, unit_code, category_id,
                          tax_rule_id, selling_price, cost_price, is_active, created_at, updated_at
            """),
            params,
        )
        row = result.mappings().first()
        if row is None:
            await db.rollback()
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

        await _write_product_events(
            db,
            principal,
            product_id,
            "ProductUpdated",
            {"changed_fields": sorted(changes.keys())},
        )
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="SKU, barcode or related category/tax reference conflicts with existing data",
        ) from exc

    return ProductResponse(**dict(row))


@router.get(
    "/{product_id}/price-history",
    response_model=list[ProductPriceHistoryItem],
    summary="Read an immutable product price history",
)
async def get_product_price_history(
    product_id: UUID,
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("catalogue:read"))],
):
    result = await db.execute(
        text("""
            SELECT history.id, history.old_price, history.new_price,
                   history.changed_by, history.changed_at, history.change_reason
              FROM product_price_history AS history
              JOIN products AS product
                ON product.id = history.product_id
               AND product.organization_id = history.organization_id
             WHERE history.product_id = :product_id
               AND history.organization_id = :organization_id
             ORDER BY history.changed_at DESC, history.id DESC
             LIMIT 100
        """),
        {"product_id": product_id, "organization_id": principal.organization_id},
    )
    return [ProductPriceHistoryItem(**dict(row)) for row in result.mappings().all()]
