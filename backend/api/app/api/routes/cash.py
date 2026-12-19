import json
from decimal import Decimal
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import Principal, require_permission
from app.core.database import get_db, set_tenant_context
from app.schemas.cash import (
    CashMovementCreateRequest,
    CashMovementResponse,
    CashRegisterCreateRequest,
    CashRegisterResponse,
    CashSessionCloseRequest,
    CashSessionOpenRequest,
    CashSessionResponse,
)

router = APIRouter(prefix="/cash", tags=["cash"])
DbSession = Annotated[AsyncSession, Depends(get_db)]
IdempotencyHeader = Annotated[
    str,
    Header(alias="Idempotency-Key", min_length=8, max_length=128),
]


async def _expected_cash_balance(
    db: AsyncSession,
    organization_id: UUID,
    session_id: UUID,
) -> Decimal:
    result = await db.execute(
        text("""
            SELECT
                session.opening_amount
                + COALESCE((
                    SELECT SUM(payment.amount)
                      FROM payments AS payment
                      JOIN sales AS sale
                        ON sale.id = payment.sale_id
                       AND sale.organization_id = payment.organization_id
                     WHERE payment.organization_id = :organization_id
                       AND sale.cash_session_id = session.id
                       AND payment.method = 'cash'
                       AND payment.state = 'captured'
                ), 0)
                + COALESCE((
                    SELECT SUM(
                        CASE movement.movement_type
                            WHEN 'cash_in' THEN movement.amount
                            WHEN 'float' THEN movement.amount
                            WHEN 'cash_out' THEN -movement.amount
                            WHEN 'cash_drop' THEN -movement.amount
                        END
                    )
                      FROM cash_movements AS movement
                     WHERE movement.organization_id = :organization_id
                       AND movement.cash_session_id = session.id
                ), 0) AS expected_amount
              FROM cash_sessions AS session
             WHERE session.id = :session_id
               AND session.organization_id = :organization_id
        """),
        {"organization_id": organization_id, "session_id": session_id},
    )
    amount = result.scalar_one_or_none()
    if amount is None:
        raise HTTPException(status_code=404, detail="Cash session not found")
    return Decimal(amount).quantize(Decimal("0.01"))


async def _session_response(
    db: AsyncSession,
    organization_id: UUID,
    row: dict,
) -> CashSessionResponse:
    await set_tenant_context(db, organization_id)
    expected = await _expected_cash_balance(db, organization_id, row["id"])
    counted = row["counted_closing_amount"]
    difference = (Decimal(counted) - expected) if counted is not None else None
    return CashSessionResponse(
        id=row["id"],
        register_id=row["register_id"],
        register_name=row["register_name"],
        status=row["status"],
        opening_amount=row["opening_amount"],
        expected_closing_amount=row["expected_closing_amount"] or expected,
        counted_closing_amount=counted,
        difference_amount=difference,
        opened_at=row["opened_at"],
        closed_at=row["closed_at"],
    )


async def _write_cash_event(
    db: AsyncSession,
    principal: Principal,
    aggregate_type: str,
    aggregate_id: UUID,
    event_type: str,
    metadata: dict,
) -> None:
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
            "metadata": json.dumps(metadata),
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
            "payload": json.dumps({
                "organization_id": str(principal.organization_id),
                f"{aggregate_type}_id": str(aggregate_id),
                **metadata,
            }),
        },
    )


@router.get(
    "/registers",
    response_model=list[CashRegisterResponse],
    summary="List cash registers",
)
async def list_cash_registers(
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("cash:read"))],
):
    result = await db.execute(
        text("""
            SELECT id, branch_id, code, name, is_active, created_at
              FROM cash_registers
             WHERE organization_id = :organization_id
             ORDER BY code ASC
        """),
        {"organization_id": principal.organization_id},
    )
    return [CashRegisterResponse(**dict(row)) for row in result.mappings().all()]


@router.post(
    "/registers",
    response_model=CashRegisterResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a cash register",
)
async def create_cash_register(
    payload: CashRegisterCreateRequest,
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("cash:register:write"))],
):
    register_id = uuid4()
    try:
        result = await db.execute(
            text("""
                INSERT INTO cash_registers (id, organization_id, branch_id, code, name)
                VALUES (:id, :organization_id, :branch_id, :code, :name)
                RETURNING id, branch_id, code, name, is_active, created_at
            """),
            {
                "id": register_id,
                "organization_id": principal.organization_id,
                "branch_id": payload.branch_id,
                "code": payload.code.upper(),
                "name": payload.name,
            },
        )
        row = result.mappings().one()
        await _write_cash_event(
            db,
            principal,
            "cash_register",
            register_id,
            "CashRegisterCreated",
            {"code": payload.code.upper(), "branch_id": str(payload.branch_id)},
        )
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Register code or branch conflicts with existing organisation data",
        ) from exc
    return CashRegisterResponse(**dict(row))


@router.get(
    "/sessions/open",
    response_model=list[CashSessionResponse],
    summary="List currently open cash sessions",
)
async def list_open_cash_sessions(
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("cash:read"))],
):
    result = await db.execute(
        text("""
            SELECT session.id, session.register_id, register.name AS register_name,
                   session.status, session.opening_amount, session.expected_closing_amount,
                   session.counted_closing_amount, session.opened_at, session.closed_at
              FROM cash_sessions AS session
              JOIN cash_registers AS register
                ON register.id = session.register_id
               AND register.organization_id = session.organization_id
             WHERE session.organization_id = :organization_id
               AND session.status = 'open'
             ORDER BY session.opened_at DESC
        """),
        {"organization_id": principal.organization_id},
    )
    rows = result.mappings().all()
    return [
        await _session_response(db, principal.organization_id, dict(row))
        for row in rows
    ]


@router.post(
    "/sessions/open",
    response_model=CashSessionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Open a cashier session",
)
async def open_cash_session(
    payload: CashSessionOpenRequest,
    idempotency_key: IdempotencyHeader,
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("cash:write"))],
):
    existing = await db.execute(
        text("""
            SELECT session.id, session.register_id, register.name AS register_name,
                   session.status, session.opening_amount, session.expected_closing_amount,
                   session.counted_closing_amount, session.opened_at, session.closed_at
              FROM cash_sessions AS session
              JOIN cash_registers AS register
                ON register.id = session.register_id
               AND register.organization_id = session.organization_id
             WHERE session.organization_id = :organization_id
               AND session.idempotency_key = :idempotency_key
        """),
        {
            "organization_id": principal.organization_id,
            "idempotency_key": idempotency_key,
        },
    )
    existing_row = existing.mappings().first()
    if existing_row is not None:
        if (
            existing_row["register_id"] != payload.register_id
            or existing_row["opening_amount"] != payload.opening_amount
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Idempotency key was already used with a different opening request",
            )
        return await _session_response(db, principal.organization_id, dict(existing_row))

    register_result = await db.execute(
        text("""
            SELECT id, name
              FROM cash_registers
             WHERE id = :register_id
               AND organization_id = :organization_id
               AND is_active = TRUE
             FOR UPDATE
        """),
        {
            "register_id": payload.register_id,
            "organization_id": principal.organization_id,
        },
    )
    register = register_result.mappings().first()
    if register is None:
        raise HTTPException(status_code=404, detail="Cash register not found")

    # Recheck after the register lock so concurrent retries return the original session.
    retry_result = await db.execute(
        text("""
            SELECT session.id, session.register_id, register.name AS register_name,
                   session.status, session.opening_amount, session.expected_closing_amount,
                   session.counted_closing_amount, session.opened_at, session.closed_at
              FROM cash_sessions AS session
              JOIN cash_registers AS register
                ON register.id = session.register_id
               AND register.organization_id = session.organization_id
             WHERE session.organization_id = :organization_id
               AND session.idempotency_key = :idempotency_key
        """),
        {
            "organization_id": principal.organization_id,
            "idempotency_key": idempotency_key,
        },
    )
    retry_row = retry_result.mappings().first()
    if retry_row is not None:
        if (
            retry_row["register_id"] != payload.register_id
            or retry_row["opening_amount"] != payload.opening_amount
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Idempotency key was already used with a different opening request",
            )
        return await _session_response(db, principal.organization_id, dict(retry_row))

    session_id = uuid4()
    try:
        await db.execute(
            text("""
                INSERT INTO cash_sessions (
                    id, organization_id, register_id, opened_by,
                    opening_amount, status, idempotency_key
                )
                VALUES (
                    :id, :organization_id, :register_id, :opened_by,
                    :opening_amount, 'open', :idempotency_key
                )
            """),
            {
                "id": session_id,
                "organization_id": principal.organization_id,
                "register_id": payload.register_id,
                "opened_by": principal.user_id,
                "opening_amount": payload.opening_amount,
                "idempotency_key": idempotency_key,
            },
        )
        await _write_cash_event(
            db,
            principal,
            "cash_session",
            session_id,
            "CashSessionOpened",
            {
                "register_id": str(payload.register_id),
                "opening_amount": str(payload.opening_amount),
            },
        )
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This register already has an open session or the idempotency key was reused",
        ) from exc

    await set_tenant_context(db, principal.organization_id, principal.user_id)
    stored = await db.execute(
        text("""
            SELECT id, register_id, status, opening_amount, expected_closing_amount,
                   counted_closing_amount, opened_at, closed_at
              FROM cash_sessions
             WHERE id = :session_id AND organization_id = :organization_id
        """),
        {"session_id": session_id, "organization_id": principal.organization_id},
    )
    saved = dict(stored.mappings().one())
    saved["register_name"] = register["name"]
    return await _session_response(db, principal.organization_id, saved)


@router.post(
    "/sessions/{session_id}/movements",
    response_model=CashMovementResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record an auditable cash movement",
)
async def create_cash_movement(
    session_id: UUID,
    payload: CashMovementCreateRequest,
    idempotency_key: IdempotencyHeader,
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("cash:write"))],
):
    existing = await db.execute(
        text("""
            SELECT id, cash_session_id, movement_type, amount, reason, reference, created_at
              FROM cash_movements
             WHERE organization_id = :organization_id
               AND idempotency_key = :idempotency_key
        """),
        {
            "organization_id": principal.organization_id,
            "idempotency_key": idempotency_key,
        },
    )
    existing_row = existing.mappings().first()
    if existing_row is not None:
        if (
            existing_row["cash_session_id"] != session_id
            or existing_row["movement_type"] != payload.movement_type
            or existing_row["amount"] != payload.amount
            or existing_row["reason"] != payload.reason
            or existing_row["reference"] != payload.reference
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Idempotency key was already used with a different cash movement",
            )
        return CashMovementResponse(**dict(existing_row))

    session_result = await db.execute(
        text("""
            SELECT id, status
              FROM cash_sessions
             WHERE id = :session_id AND organization_id = :organization_id
             FOR UPDATE
        """),
        {"session_id": session_id, "organization_id": principal.organization_id},
    )
    cash_session = session_result.mappings().first()
    if cash_session is None:
        raise HTTPException(status_code=404, detail="Cash session not found")
    if cash_session["status"] != "open":
        raise HTTPException(status_code=409, detail="Cash session is not open")

    # The session lock serializes cash writes; recheck idempotency after acquiring it.
    retry_movement = await db.execute(
        text("""
            SELECT id, cash_session_id, movement_type, amount, reason, reference, created_at
              FROM cash_movements
             WHERE organization_id = :organization_id
               AND idempotency_key = :idempotency_key
        """),
        {
            "organization_id": principal.organization_id,
            "idempotency_key": idempotency_key,
        },
    )
    retry_row = retry_movement.mappings().first()
    if retry_row is not None:
        if (
            retry_row["cash_session_id"] != session_id
            or retry_row["movement_type"] != payload.movement_type
            or retry_row["amount"] != payload.amount
            or retry_row["reason"] != payload.reason
            or retry_row["reference"] != payload.reference
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Idempotency key was already used with a different cash movement",
            )
        return CashMovementResponse(**dict(retry_row))

    if payload.movement_type in {"cash_out", "cash_drop"}:
        available = await _expected_cash_balance(db, principal.organization_id, session_id)
        if payload.amount > available:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cash movement exceeds the available register balance",
            )

    movement_id = uuid4()
    try:
        result = await db.execute(
            text("""
                INSERT INTO cash_movements (
                    id, organization_id, cash_session_id, movement_type,
                    amount, reason, reference, created_by, idempotency_key
                )
                VALUES (
                    :id, :organization_id, :cash_session_id, :movement_type,
                    :amount, :reason, :reference, :created_by, :idempotency_key
                )
                RETURNING id, cash_session_id, movement_type, amount, reason, reference, created_at
            """),
            {
                "id": movement_id,
                "organization_id": principal.organization_id,
                "cash_session_id": session_id,
                "movement_type": payload.movement_type,
                "amount": payload.amount,
                "reason": payload.reason,
                "reference": payload.reference,
                "created_by": principal.user_id,
                "idempotency_key": idempotency_key,
            },
        )
        row = result.mappings().one()
        await _write_cash_event(
            db,
            principal,
            "cash_movement",
            movement_id,
            "CashMovementRecorded",
            {
                "session_id": str(session_id),
                "movement_type": payload.movement_type,
                "amount": str(payload.amount),
            },
        )
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cash movement request conflicts with an existing idempotency key",
        ) from exc
    return CashMovementResponse(**dict(row))


@router.post(
    "/sessions/{session_id}/close",
    response_model=CashSessionResponse,
    summary="Close and reconcile a cashier session",
)
async def close_cash_session(
    session_id: UUID,
    payload: CashSessionCloseRequest,
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("cash:write"))],
):
    result = await db.execute(
        text("""
            SELECT session.id, session.register_id, register.name AS register_name,
                   session.status, session.opening_amount, session.expected_closing_amount,
                   session.counted_closing_amount, session.opened_at, session.closed_at
              FROM cash_sessions AS session
              JOIN cash_registers AS register
                ON register.id = session.register_id
               AND register.organization_id = session.organization_id
             WHERE session.id = :session_id
               AND session.organization_id = :organization_id
             FOR UPDATE OF session
        """),
        {"session_id": session_id, "organization_id": principal.organization_id},
    )
    row = result.mappings().first()
    if row is None:
        raise HTTPException(status_code=404, detail="Cash session not found")

    if row["status"] != "open":
        if row["counted_closing_amount"] == payload.counted_closing_amount:
            return await _session_response(db, principal.organization_id, dict(row))
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cash session is already closed with a different counted amount",
        )

    expected = await _expected_cash_balance(db, principal.organization_id, session_id)
    await db.execute(
        text("""
            UPDATE cash_sessions
               SET status = 'closed',
                   counted_closing_amount = :counted_amount,
                   expected_closing_amount = :expected_amount,
                   closed_by = :closed_by,
                   closed_at = now()
             WHERE id = :session_id AND organization_id = :organization_id
        """),
        {
            "counted_amount": payload.counted_closing_amount,
            "expected_amount": expected,
            "closed_by": principal.user_id,
            "session_id": session_id,
            "organization_id": principal.organization_id,
        },
    )
    await _write_cash_event(
        db,
        principal,
        "cash_session",
        session_id,
        "CashSessionClosed",
        {
            "expected_amount": str(expected),
            "counted_amount": str(payload.counted_closing_amount),
            "difference_amount": str(payload.counted_closing_amount - expected),
        },
    )
    await db.commit()

    await set_tenant_context(db, principal.organization_id, principal.user_id)
    closed_result = await db.execute(
        text("""
            SELECT session.id, session.register_id, register.name AS register_name,
                   session.status, session.opening_amount, session.expected_closing_amount,
                   session.counted_closing_amount, session.opened_at, session.closed_at
              FROM cash_sessions AS session
              JOIN cash_registers AS register
                ON register.id = session.register_id
               AND register.organization_id = session.organization_id
             WHERE session.id = :session_id
               AND session.organization_id = :organization_id
        """),
        {"session_id": session_id, "organization_id": principal.organization_id},
    )
    return await _session_response(
        db, principal.organization_id, dict(closed_result.mappings().one())
    )
