import json
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import Principal, require_permission
from app.core.database import get_db
from app.schemas.accounting import (
    AccountingAccountCreateRequest,
    AccountingAccountResponse,
    AccountingAccountUpdateRequest,
    AccountingMappingResponse,
    AccountingMappingUpdateRequest,
    AccountingPeriodCreateRequest,
    AccountingPeriodResponse,
    TaxRuleCreateRequest,
    TaxRuleResponse,
)

router = APIRouter(prefix="/accounting", tags=["accounting"])
DbSession = Annotated[AsyncSession, Depends(get_db)]

ACCOUNT_MAPPING_CLASSES = {
    "cash_account_id": "asset",
    "bank_transfer_account_id": "asset",
    "tpe_clearing_account_id": "asset",
    "sales_revenue_account_id": "income",
    "output_tax_account_id": "liability",
    "inventory_account_id": "asset",
    "cost_of_goods_sold_account_id": "expense",
    "accounts_payable_account_id": "liability",
    "input_tax_account_id": "asset",
}


async def _write_accounting_event(
    db: AsyncSession,
    principal: Principal,
    subject_type: str,
    subject_id: UUID,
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
            "subject_type": subject_type,
            "subject_id": subject_id,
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
            "aggregate_type": subject_type,
            "aggregate_id": subject_id,
            "event_type": event_type,
            "payload": json.dumps({
                "organization_id": str(principal.organization_id),
                "aggregate_id": str(subject_id),
                **metadata,
            }),
        },
    )


@router.get(
    "/accounts",
    response_model=list[AccountingAccountResponse],
    summary="List organisation chart-of-account entries",
)
async def list_accounts(
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("finance:read"))],
):
    result = await db.execute(
        text("""
            SELECT id, parent_id, account_code, account_name, account_class,
                   is_postable, is_active, created_at
              FROM chart_of_accounts
             WHERE organization_id = :organization_id
             ORDER BY account_code ASC
             LIMIT 1000
        """),
        {"organization_id": principal.organization_id},
    )
    return [AccountingAccountResponse(**dict(row)) for row in result.mappings().all()]


@router.post(
    "/accounts",
    response_model=AccountingAccountResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a chart-of-account entry",
)
async def create_account(
    payload: AccountingAccountCreateRequest,
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("finance:write"))],
):
    account_id = uuid4()
    try:
        result = await db.execute(
            text("""
                INSERT INTO chart_of_accounts (
                    id, organization_id, parent_id, account_code, account_name,
                    account_class, is_postable
                )
                VALUES (
                    :id, :organization_id, :parent_id, :account_code, :account_name,
                    :account_class, :is_postable
                )
                RETURNING id, parent_id, account_code, account_name, account_class,
                          is_postable, is_active, created_at
            """),
            {
                "id": account_id,
                "organization_id": principal.organization_id,
                **payload.model_dump(),
            },
        )
        row = result.mappings().one()
        await _write_accounting_event(
            db,
            principal,
            "chart_of_account",
            account_id,
            "AccountingAccountCreated",
            {
                "account_code": payload.account_code,
                "account_class": payload.account_class,
            },
        )
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Account code or parent account conflicts with existing organisation data",
        ) from exc
    return AccountingAccountResponse(**dict(row))


@router.patch(
    "/accounts/{account_id}",
    response_model=AccountingAccountResponse,
    summary="Rename or deactivate an account",
)
async def update_account(
    account_id: UUID,
    payload: AccountingAccountUpdateRequest,
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("finance:write"))],
):
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No fields supplied",
        )
    assignments = [f"{column} = :{column}" for column in changes]
    result = await db.execute(
        text(f"""
            UPDATE chart_of_accounts
               SET {", ".join(assignments)}
             WHERE id = :account_id AND organization_id = :organization_id
            RETURNING id, parent_id, account_code, account_name, account_class,
                      is_postable, is_active, created_at
        """),
        {
            **changes,
            "account_id": account_id,
            "organization_id": principal.organization_id,
        },
    )
    row = result.mappings().first()
    if row is None:
        await db.rollback()
        raise HTTPException(status_code=404, detail="Account not found")

    await _write_accounting_event(
        db,
        principal,
        "chart_of_account",
        account_id,
        "AccountingAccountUpdated",
        {"changed_fields": sorted(changes)},
    )
    await db.commit()
    return AccountingAccountResponse(**dict(row))


@router.get(
    "/mapping",
    response_model=AccountingMappingResponse | None,
    summary="Read the organisation sale posting map",
)
async def get_accounting_mapping(
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("finance:read"))],
):
    result = await db.execute(
        text("""
            SELECT id, cash_account_id, bank_transfer_account_id, tpe_clearing_account_id,
                   sales_revenue_account_id, output_tax_account_id, inventory_account_id,
                   cost_of_goods_sold_account_id, accounts_payable_account_id,
                   input_tax_account_id, updated_at
              FROM organization_accounting_mappings
             WHERE organization_id = :organization_id
        """),
        {"organization_id": principal.organization_id},
    )
    row = result.mappings().first()
    return AccountingMappingResponse(**dict(row)) if row else None


@router.put(
    "/mapping",
    response_model=AccountingMappingResponse,
    summary="Configure accounts used when posting sales",
)
async def save_accounting_mapping(
    payload: AccountingMappingUpdateRequest,
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("finance:write"))],
):
    # Match purchase posting: lock the mapping row before mapped accounts.
    await db.execute(
        text("""
            SELECT id
              FROM organization_accounting_mappings
             WHERE organization_id = :organization_id
             FOR UPDATE
        """),
        {"organization_id": principal.organization_id},
    )
    account_ids = {
        field: getattr(payload, field)
        for field in ACCOUNT_MAPPING_CLASSES
        if getattr(payload, field) is not None
    }
    expected_ids = set(account_ids.values())
    result = await db.execute(
        text("""
            SELECT id, account_class, is_postable, is_active
              FROM chart_of_accounts
             WHERE organization_id = :organization_id
               AND id = ANY(:account_ids)
             FOR UPDATE
        """),
        {
            "organization_id": principal.organization_id,
            "account_ids": list(expected_ids),
        },
    )
    accounts = {row["id"]: dict(row) for row in result.mappings().all()}
    if set(accounts) != expected_ids:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Every mapped account must belong to this organisation",
        )

    for field, expected_class in ACCOUNT_MAPPING_CLASSES.items():
        account_id = getattr(payload, field)
        if account_id is None:
            continue
        account = accounts[account_id]
        if account["account_class"] != expected_class:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"{field} must reference an {expected_class} account",
            )
        if not account["is_active"] or not account["is_postable"]:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"{field} must reference an active postable account",
            )

    mapping_id = uuid4()
    params = {
        "id": mapping_id,
        "organization_id": principal.organization_id,
        **payload.model_dump(),
    }
    result = await db.execute(
        text("""
            INSERT INTO organization_accounting_mappings (
                id, organization_id, cash_account_id, bank_transfer_account_id,
                tpe_clearing_account_id, sales_revenue_account_id, output_tax_account_id,
                inventory_account_id, cost_of_goods_sold_account_id,
                accounts_payable_account_id, input_tax_account_id, updated_at
            )
            VALUES (
                :id, :organization_id, :cash_account_id, :bank_transfer_account_id,
                :tpe_clearing_account_id, :sales_revenue_account_id, :output_tax_account_id,
                :inventory_account_id, :cost_of_goods_sold_account_id,
                :accounts_payable_account_id, :input_tax_account_id, now()
            )
            ON CONFLICT (organization_id)
            DO UPDATE SET
                cash_account_id = EXCLUDED.cash_account_id,
                bank_transfer_account_id = EXCLUDED.bank_transfer_account_id,
                tpe_clearing_account_id = EXCLUDED.tpe_clearing_account_id,
                sales_revenue_account_id = EXCLUDED.sales_revenue_account_id,
                output_tax_account_id = EXCLUDED.output_tax_account_id,
                inventory_account_id = EXCLUDED.inventory_account_id,
                cost_of_goods_sold_account_id = EXCLUDED.cost_of_goods_sold_account_id,
                accounts_payable_account_id = EXCLUDED.accounts_payable_account_id,
                input_tax_account_id = EXCLUDED.input_tax_account_id,
                updated_at = now()
            RETURNING id, cash_account_id, bank_transfer_account_id, tpe_clearing_account_id,
                      sales_revenue_account_id, output_tax_account_id, inventory_account_id,
                      cost_of_goods_sold_account_id, accounts_payable_account_id,
                      input_tax_account_id, updated_at
        """),
        params,
    )
    row = result.mappings().one()
    await _write_accounting_event(
        db,
        principal,
        "accounting_mapping",
        row["id"],
        "AccountingMappingUpdated",
        {"mapped_account_count": len(expected_ids)},
    )
    await db.commit()
    return AccountingMappingResponse(**dict(row))


@router.get(
    "/tax-rules",
    response_model=list[TaxRuleResponse],
    summary="List organisation tax rules",
)
async def list_tax_rules(
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("finance:read"))],
):
    result = await db.execute(
        text("""
            SELECT id, code, label, rate, valid_from, valid_until, is_active
              FROM tax_rules
             WHERE organization_id = :organization_id
             ORDER BY code ASC, valid_from DESC
        """),
        {"organization_id": principal.organization_id},
    )
    return [TaxRuleResponse(**dict(row)) for row in result.mappings().all()]


@router.post(
    "/tax-rules",
    response_model=TaxRuleResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an effective-dated tax rule",
)
async def create_tax_rule(
    payload: TaxRuleCreateRequest,
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("finance:write"))],
):
    # Serialise effective-date checks per organisation to prevent concurrent overlaps.
    await db.execute(
        text("""
            SELECT id FROM organizations
             WHERE id = :organization_id
             FOR UPDATE
        """),
        {"organization_id": principal.organization_id},
    )
    overlap = await db.execute(
        text("""
            SELECT id
              FROM tax_rules
             WHERE organization_id = :organization_id
               AND code = :code
               AND daterange(valid_from, COALESCE(valid_until + 1, 'infinity'::date), '[)')
                   && daterange(:valid_from, COALESCE(:valid_until + 1, 'infinity'::date), '[)')
             LIMIT 1
        """),
        {
            "organization_id": principal.organization_id,
            "code": payload.code,
            "valid_from": payload.valid_from,
            "valid_until": payload.valid_until,
        },
    )
    if overlap.first() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Tax rule effective dates overlap an existing rule with the same code",
        )

    rule_id = uuid4()
    try:
        result = await db.execute(
            text("""
                INSERT INTO tax_rules (
                    id, organization_id, code, label, rate, valid_from, valid_until
                )
                VALUES (
                    :id, :organization_id, :code, :label, :rate, :valid_from, :valid_until
                )
                RETURNING id, code, label, rate, valid_from, valid_until, is_active
            """),
            {
                "id": rule_id,
                "organization_id": principal.organization_id,
                **payload.model_dump(),
            },
        )
        row = result.mappings().one()
        await _write_accounting_event(
            db,
            principal,
            "tax_rule",
            rule_id,
            "TaxRuleCreated",
            {"code": payload.code, "rate": str(payload.rate)},
        )
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Tax rule code and effective date must be unique within the organisation",
        ) from exc
    return TaxRuleResponse(**dict(row))


@router.get(
    "/periods",
    response_model=list[AccountingPeriodResponse],
    summary="List accounting periods",
)
async def list_accounting_periods(
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("finance:read"))],
):
    result = await db.execute(
        text("""
            SELECT id, name, starts_on, ends_on, status, created_at
              FROM accounting_periods
             WHERE organization_id = :organization_id
             ORDER BY starts_on DESC
        """),
        {"organization_id": principal.organization_id},
    )
    return [AccountingPeriodResponse(**dict(row)) for row in result.mappings().all()]


@router.post(
    "/periods",
    response_model=AccountingPeriodResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an open accounting period",
)
async def create_accounting_period(
    payload: AccountingPeriodCreateRequest,
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("finance:write"))],
):
    # Serialise period creation per organisation to prevent concurrent overlap races.
    await db.execute(
        text("""
            SELECT id FROM organizations
             WHERE id = :organization_id
             FOR UPDATE
        """),
        {"organization_id": principal.organization_id},
    )

    overlap = await db.execute(
        text("""
            SELECT id
              FROM accounting_periods
             WHERE organization_id = :organization_id
               AND starts_on <= :ends_on
               AND ends_on >= :starts_on
             LIMIT 1
             FOR UPDATE
        """),
        {
            "organization_id": principal.organization_id,
            "starts_on": payload.starts_on,
            "ends_on": payload.ends_on,
        },
    )
    if overlap.first() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The requested period overlaps an existing accounting period",
        )

    period_id = uuid4()
    try:
        result = await db.execute(
            text("""
                INSERT INTO accounting_periods (id, organization_id, name, starts_on, ends_on)
                VALUES (:id, :organization_id, :name, :starts_on, :ends_on)
                RETURNING id, name, starts_on, ends_on, status, created_at
            """),
            {
                "id": period_id,
                "organization_id": principal.organization_id,
                **payload.model_dump(),
            },
        )
        row = result.mappings().one()
        await _write_accounting_event(
            db,
            principal,
            "accounting_period",
            period_id,
            "AccountingPeriodCreated",
            {"name": payload.name},
        )
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An accounting period with this name already exists",
        ) from exc
    return AccountingPeriodResponse(**dict(row))
