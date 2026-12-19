import json
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import Principal, require_permission
from app.core.database import get_db
from app.schemas.categories import (
    CategoryCreateRequest,
    CategoryResponse,
    CategoryUpdateRequest,
)

router = APIRouter(prefix="/categories", tags=["catalogue"])
DbSession = Annotated[AsyncSession, Depends(get_db)]


async def _write_category_events(
    db: AsyncSession,
    principal: Principal,
    category_id: UUID,
    event_type: str,
    metadata: dict,
) -> None:
    await db.execute(
        text("""
            INSERT INTO audit_events
                (organization_id, actor_user_id, action, subject_type, subject_id, metadata)
            VALUES
                (:organization_id, :actor_user_id, :action, 'product_category', :subject_id,
                 CAST(:metadata AS jsonb))
        """),
        {
            "organization_id": principal.organization_id,
            "actor_user_id": principal.user_id,
            "action": f"catalogue.category.{event_type.lower()}",
            "subject_id": category_id,
            "metadata": json.dumps(metadata),
        },
    )
    await db.execute(
        text("""
            INSERT INTO outbox_events
                (organization_id, aggregate_type, aggregate_id, event_type, payload)
            VALUES
                (:organization_id, 'product_category', :aggregate_id, :event_type,
                 CAST(:payload AS jsonb))
        """),
        {
            "organization_id": principal.organization_id,
            "aggregate_id": category_id,
            "event_type": event_type,
            "payload": json.dumps({
                "category_id": str(category_id),
                "organization_id": str(principal.organization_id),
                **metadata,
            }),
        },
    )


@router.get("", response_model=list[CategoryResponse], summary="List product categories")
async def list_categories(
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("catalogue:read"))],
):
    result = await db.execute(
        text("""
            SELECT id, parent_id, name, code, is_active, created_at
              FROM product_categories
             WHERE organization_id = :organization_id AND is_active = TRUE
             ORDER BY name ASC, id ASC
        """),
        {"organization_id": principal.organization_id},
    )
    return [CategoryResponse(**dict(row)) for row in result.mappings().all()]


@router.post(
    "",
    response_model=CategoryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a product category",
)
async def create_category(
    payload: CategoryCreateRequest,
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("catalogue:write"))],
):
    category_id = uuid4()
    try:
        result = await db.execute(
            text("""
                INSERT INTO product_categories (id, organization_id, parent_id, name, code)
                VALUES (:id, :organization_id, :parent_id, :name, :code)
                RETURNING id, parent_id, name, code, is_active, created_at
            """),
            {
                "id": category_id,
                "organization_id": principal.organization_id,
                **payload.model_dump(),
            },
        )
        row = result.mappings().one()
        await _write_category_events(
            db,
            principal,
            category_id,
            "CategoryCreated",
            {"name": payload.name, "code": payload.code},
        )
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Category code or parent category conflicts with existing data",
        ) from exc

    return CategoryResponse(**dict(row))


@router.patch(
    "/{category_id}",
    response_model=CategoryResponse,
    summary="Update a product category",
)
async def update_category(
    category_id: UUID,
    payload: CategoryUpdateRequest,
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("catalogue:write"))],
):
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No fields supplied",
        )

    assignments = [f"{column} = :{column}" for column in changes]
    params: dict[str, object] = {
        **changes,
        "category_id": category_id,
        "organization_id": principal.organization_id,
    }

    try:
        result = await db.execute(
            text(f"""
                UPDATE product_categories
                   SET {", ".join(assignments)}
                 WHERE id = :category_id AND organization_id = :organization_id
                RETURNING id, parent_id, name, code, is_active, created_at
            """),
            params,
        )
        row = result.mappings().first()
        if row is None:
            await db.rollback()
            raise HTTPException(status_code=404, detail="Category not found")

        await _write_category_events(
            db,
            principal,
            category_id,
            "CategoryUpdated",
            {"changed_fields": sorted(changes.keys())},
        )
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Category code or parent category conflicts with existing data",
        ) from exc

    return CategoryResponse(**dict(row))
