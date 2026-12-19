import json
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import Principal, require_permission
from app.core.database import get_db
from app.schemas.branches import BranchCreateRequest, BranchResponse

router = APIRouter(prefix="/branches", tags=["organisation"])
DbSession = Annotated[AsyncSession, Depends(get_db)]


@router.get("", response_model=list[BranchResponse], summary="List organisation branches")
async def list_branches(
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("organization:read"))],
):
    result = await db.execute(
        text("""
            SELECT id, code, name, timezone, is_active, created_at
              FROM branches
             WHERE organization_id = :organization_id
             ORDER BY code ASC
        """),
        {"organization_id": principal.organization_id},
    )
    return [BranchResponse(**dict(row)) for row in result.mappings().all()]


@router.post(
    "",
    response_model=BranchResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an organisation branch",
)
async def create_branch(
    payload: BranchCreateRequest,
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("settings:write"))],
):
    branch_id = uuid4()
    try:
        result = await db.execute(
            text("""
                INSERT INTO branches (id, organization_id, code, name, timezone)
                VALUES (:id, :organization_id, :code, :name, :timezone)
                RETURNING id, code, name, timezone, is_active, created_at
            """),
            {
                "id": branch_id,
                "organization_id": principal.organization_id,
                "code": payload.code.upper(),
                "name": payload.name,
                "timezone": payload.timezone,
            },
        )
        row = result.mappings().one()
        await db.execute(
            text("""
                INSERT INTO audit_events
                    (organization_id, actor_user_id, action, subject_type, subject_id, metadata)
                VALUES
                    (:organization_id, :actor_user_id, 'branch.created', 'branch', :subject_id,
                     CAST(:metadata AS jsonb))
            """),
            {
                "organization_id": principal.organization_id,
                "actor_user_id": principal.user_id,
                "subject_id": branch_id,
                "metadata": json.dumps({"code": payload.code.upper()}),
            },
        )
        await db.execute(
            text("""
                INSERT INTO outbox_events
                    (organization_id, aggregate_type, aggregate_id, event_type, payload)
                VALUES
                    (:organization_id, 'branch', :aggregate_id, 'BranchCreated',
                     CAST(:payload AS jsonb))
            """),
            {
                "organization_id": principal.organization_id,
                "aggregate_id": branch_id,
                "payload": json.dumps({
                    "branch_id": str(branch_id),
                    "organization_id": str(principal.organization_id),
                    "code": payload.code.upper(),
                }),
            },
        )
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A branch with this code already exists",
        ) from exc
    return BranchResponse(**dict(row))
