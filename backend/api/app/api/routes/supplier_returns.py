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
from app.api.routes.inventory import _stock_balance
from app.core.database import get_db
from app.domain.money import money
from app.schemas.supplier_returns import (
    SupplierReturnCreateRequest,
    SupplierReturnItemResponse,
    SupplierReturnResponse,
    SupplierReturnSummaryResponse,
)

router = APIRouter(prefix="/purchases/suppliers", tags=["supplier-returns"])
DbSession = Annotated[AsyncSession, Depends(get_db)]
IdempotencyHeader = Annotated[
    str,
    Header(alias="Idempotency-Key", min_length=8, max_length=128),
]


def _calculate_supplier_return_totals(
    original_quantity: Decimal,
    original_subtotal: Decimal,
    original_tax: Decimal,
    previously_returned_quantity: Decimal,
    previously_returned_subtotal: Decimal,
    previously_returned_tax: Decimal,
    quantity_to_return: Decimal,
) -> tuple[Decimal, Decimal]:
    remaining_quantity = original_quantity - previously_returned_quantity
    if quantity_to_return <= 0 or quantity_to_return > remaining_quantity:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Return quantity exceeds the unreturned received quantity",
        )
    remaining_subtotal = money(
        original_subtotal - previously_returned_subtotal
    )
    remaining_tax = money(original_tax - previously_returned_tax)
    if quantity_to_return == remaining_quantity:
        return remaining_subtotal, remaining_tax

    allocated_subtotal = money(
        original_subtotal * quantity_to_return / original_quantity
    )
    allocated_tax = money(
        original_tax * quantity_to_return / original_quantity
    )
    return (
        min(allocated_subtotal, remaining_subtotal),
        min(allocated_tax, remaining_tax),
    )


def _fingerprint(payload: SupplierReturnCreateRequest) -> str:
    data = {
        "receipt_id": str(payload.receipt_id),
        "supplier_credit_note": payload.supplier_credit_note,
        "reason": payload.reason,
        "items": [
            {
                "receipt_item_id": str(item.receipt_item_id),
                "quantity_returned": str(item.quantity_returned),
            }
            for item in sorted(
                payload.items,
                key=lambda item: str(item.receipt_item_id),
            )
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


async def _write_event(
    db: AsyncSession,
    principal: Principal,
    return_id: UUID,
    supplier_id: UUID,
    receipt_id: UUID,
    return_reference: str,
    amount: Decimal,
    journal_entry_id: UUID,
) -> None:
    payload = {
        "organization_id": str(principal.organization_id),
        "supplier_return_id": str(return_id),
        "supplier_id": str(supplier_id),
        "receipt_id": str(receipt_id),
        "return_reference": return_reference,
        "total_amount": str(amount),
        "journal_entry_id": str(journal_entry_id),
    }
    await db.execute(
        text("""
            INSERT INTO audit_events (
                organization_id, actor_user_id, action, subject_type, subject_id, metadata
            )
            VALUES (
                :organization_id, :actor_user_id, 'supplierreturn.posted',
                'supplier_return', :subject_id, CAST(:metadata AS jsonb)
            )
        """),
        {
            "organization_id": principal.organization_id,
            "actor_user_id": principal.user_id,
            "subject_id": return_id,
            "metadata": json.dumps(payload),
        },
    )
    await db.execute(
        text("""
            INSERT INTO outbox_events (
                organization_id, aggregate_type, aggregate_id, event_type, payload
            )
            VALUES (
                :organization_id, 'supplier_return', :aggregate_id,
                'SupplierReturnPosted', CAST(:payload AS jsonb)
            )
        """),
        {
            "organization_id": principal.organization_id,
            "aggregate_id": return_id,
            "payload": json.dumps(payload),
        },
    )


async def _return_detail(
    db: AsyncSession,
    organization_id: UUID,
    return_id: UUID,
) -> SupplierReturnResponse:
    result = await db.execute(
        text("""
            SELECT id, supplier_id, purchase_id, receipt_id, return_reference,
                   supplier_credit_note, reason, branch_id, warehouse_id,
                   journal_entry_id, subtotal, tax_total, total_amount, returned_at
              FROM supplier_returns
             WHERE id = :return_id
               AND organization_id = :organization_id
        """),
        {"return_id": return_id, "organization_id": organization_id},
    )
    header = result.mappings().first()
    if header is None:
        raise HTTPException(status_code=404, detail="Supplier return not found")

    items_result = await db.execute(
        text("""
            SELECT line.id, line.receipt_item_id, line.product_id,
                   product.name AS product_name, line.quantity_returned,
                   line.unit_cost, line.subtotal, line.tax_amount, line.total_amount
              FROM supplier_return_items AS line
              JOIN products AS product
                ON product.id = line.product_id
               AND product.organization_id = line.organization_id
             WHERE line.supplier_return_id = :return_id
               AND line.organization_id = :organization_id
             ORDER BY product.name, line.id
        """),
        {"return_id": return_id, "organization_id": organization_id},
    )
    return SupplierReturnResponse(
        **dict(header),
        items=[
            SupplierReturnItemResponse(**dict(row))
            for row in items_result.mappings().all()
        ],
    )


@router.get(
    "/{supplier_id}/returns",
    response_model=list[SupplierReturnSummaryResponse],
    summary="List posted returns for a supplier",
)
async def list_supplier_returns(
    supplier_id: UUID,
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("purchases:read"))],
    limit: int = Query(default=100, ge=1, le=500),
):
    result = await db.execute(
        text("""
            SELECT supplier_return.id, supplier_return.receipt_id,
                   supplier_return.return_reference,
                   supplier_return.supplier_credit_note, supplier_return.reason,
                   supplier_return.total_amount, supplier_return.returned_at,
                   COUNT(line.id)::INTEGER AS item_count
              FROM supplier_returns AS supplier_return
              LEFT JOIN supplier_return_items AS line
                ON line.supplier_return_id = supplier_return.id
               AND line.organization_id = supplier_return.organization_id
             WHERE supplier_return.organization_id = :organization_id
               AND supplier_return.supplier_id = :supplier_id
             GROUP BY supplier_return.id
             ORDER BY supplier_return.returned_at DESC, supplier_return.id DESC
             LIMIT :limit
        """),
        {
            "organization_id": principal.organization_id,
            "supplier_id": supplier_id,
            "limit": limit,
        },
    )
    return [
        SupplierReturnSummaryResponse(**dict(row))
        for row in result.mappings().all()
    ]


@router.get(
    "/{supplier_id}/returns/{return_id}",
    response_model=SupplierReturnResponse,
    summary="Read a posted supplier return",
)
async def get_supplier_return(
    supplier_id: UUID,
    return_id: UUID,
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("purchases:read"))],
):
    result = await db.execute(
        text("""
            SELECT id
              FROM supplier_returns
             WHERE id = :return_id
               AND supplier_id = :supplier_id
               AND organization_id = :organization_id
        """),
        {
            "return_id": return_id,
            "supplier_id": supplier_id,
            "organization_id": principal.organization_id,
        },
    )
    if result.first() is None:
        raise HTTPException(status_code=404, detail="Supplier return not found")
    return await _return_detail(db, principal.organization_id, return_id)


@router.post(
    "/{supplier_id}/returns",
    response_model=SupplierReturnResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Return received goods to the supplier and post a payable credit",
)
async def create_supplier_return(
    supplier_id: UUID,
    payload: SupplierReturnCreateRequest,
    idempotency_key: IdempotencyHeader,
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("purchases:write"))],
):
    organization_id = principal.organization_id
    fingerprint = _fingerprint(payload)
    await _lock_idempotency(db, organization_id, idempotency_key)

    existing_result = await db.execute(
        text("""
            SELECT id, request_fingerprint
              FROM supplier_returns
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
                detail="Idempotency key was already used for a different supplier return",
            )
        return await _return_detail(db, organization_id, existing["id"])

    try:
        supplier_result = await db.execute(
            text("""
                SELECT id, code, legal_name
                  FROM suppliers
                 WHERE id = :supplier_id
                   AND organization_id = :organization_id
                 FOR UPDATE
            """),
            {"supplier_id": supplier_id, "organization_id": organization_id},
        )
        supplier = supplier_result.mappings().first()
        if supplier is None:
            raise HTTPException(status_code=404, detail="Supplier not found")

        receipt_result = await db.execute(
            text("""
                SELECT receipt.id, receipt.purchase_id, receipt.branch_id,
                       receipt.warehouse_id, receipt.receipt_number,
                       purchase.status AS purchase_status
                  FROM purchase_receipts AS receipt
                  JOIN purchases AS purchase
                    ON purchase.id = receipt.purchase_id
                   AND purchase.organization_id = receipt.organization_id
                 WHERE receipt.id = :receipt_id
                   AND receipt.supplier_id = :supplier_id
                   AND receipt.organization_id = :organization_id
                 FOR UPDATE OF purchase, receipt
            """),
            {
                "receipt_id": payload.receipt_id,
                "supplier_id": supplier_id,
                "organization_id": organization_id,
            },
        )
        receipt = receipt_result.mappings().first()
        if receipt is None:
            raise HTTPException(status_code=404, detail="Supplier receipt not found")
        if receipt["purchase_status"] not in {"part_received", "received"}:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Supplier returns require a posted goods receipt",
            )

        requested_ids = sorted(
            {line.receipt_item_id for line in payload.items},
            key=str,
        )
        item_result = await db.execute(
            text("""
                SELECT receipt_item.id, receipt_item.product_id,
                       receipt_item.quantity_received, receipt_item.unit_cost,
                       receipt_item.tax_amount, receipt_item.subtotal,
                       product.name AS product_name
                  FROM purchase_receipt_items AS receipt_item
                  JOIN products AS product
                    ON product.id = receipt_item.product_id
                   AND product.organization_id = receipt_item.organization_id
                 WHERE receipt_item.receipt_id = :receipt_id
                   AND receipt_item.organization_id = :organization_id
                   AND receipt_item.id = ANY(:receipt_item_ids)
                 ORDER BY receipt_item.product_id, receipt_item.id
                 FOR UPDATE OF product, receipt_item
            """),
            {
                "receipt_id": payload.receipt_id,
                "organization_id": organization_id,
                "receipt_item_ids": requested_ids,
            },
        )
        receipt_items = item_result.mappings().all()
        if len(receipt_items) != len(requested_ids):
            raise HTTPException(
                status_code=404,
                detail="One or more return lines do not belong to this receipt",
            )

        product_ids = sorted(
            {row["product_id"] for row in receipt_items},
            key=str,
        )
        if not product_ids:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="At least one receipt item is required",
            )

        warehouse_result = await db.execute(
            text("""
                SELECT id, branch_id, is_active
                  FROM warehouses
                 WHERE id = :warehouse_id
                   AND organization_id = :organization_id
                 FOR UPDATE
            """),
            {
                "warehouse_id": receipt["warehouse_id"],
                "organization_id": organization_id,
            },
        )
        warehouse = warehouse_result.mappings().first()
        if warehouse is None:
            raise HTTPException(status_code=404, detail="Receipt warehouse not found")
        if not warehouse["is_active"]:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Reactivate the receipt warehouse before posting a supplier return",
            )

        previous_result = await db.execute(
            text("""
                SELECT receipt_item_id,
                       SUM(quantity_returned) AS returned_quantity,
                       SUM(subtotal) AS returned_subtotal,
                       SUM(tax_amount) AS returned_tax
                  FROM supplier_return_items
                 WHERE organization_id = :organization_id
                   AND receipt_id = :receipt_id
                   AND receipt_item_id = ANY(:receipt_item_ids)
                 GROUP BY receipt_item_id
            """),
            {
                "organization_id": organization_id,
                "receipt_id": payload.receipt_id,
                "receipt_item_ids": requested_ids,
            },
        )
        previous = {
            row["receipt_item_id"]: {
                "quantity": Decimal(row["returned_quantity"]),
                "subtotal": Decimal(row["returned_subtotal"]),
                "tax": Decimal(row["returned_tax"]),
            }
            for row in previous_result.mappings().all()
        }
        requested = {
            line.receipt_item_id: line.quantity_returned
            for line in payload.items
        }

        prepared_lines: list[dict] = []
        for row in receipt_items:
            item_id = row["id"]
            original_quantity = Decimal(row["quantity_received"])
            original_tax = Decimal(row["tax_amount"])
            original_cost = Decimal(row["unit_cost"])
            previous_quantity = previous.get(item_id, {}).get(
                "quantity", Decimal("0")
            )
            previous_subtotal = previous.get(item_id, {}).get(
                "subtotal",
                Decimal("0"),
            )
            previous_tax = previous.get(item_id, {}).get("tax", Decimal("0"))
            quantity_to_return = requested[item_id]
            try:
                line_subtotal, allocated_tax = _calculate_supplier_return_totals(
                    original_quantity,
                    Decimal(row["subtotal"]),
                    original_tax,
                    previous_quantity,
                    previous_subtotal,
                    previous_tax,
                    quantity_to_return,
                )
            except HTTPException as exc:
                raise HTTPException(
                    status_code=exc.status_code,
                    detail=(
                        f"Return quantity exceeds the unreturned received quantity "
                        f"for {row['product_name']}"
                    ),
                ) from exc

            line_total = money(line_subtotal + allocated_tax)
            prepared_lines.append({
                "receipt_item_id": item_id,
                "product_id": row["product_id"],
                "product_name": row["product_name"],
                "quantity_returned": quantity_to_return,
                "unit_cost": original_cost,
                "subtotal": line_subtotal,
                "tax_amount": allocated_tax,
                "total_amount": line_total,
            })

        subtotal = money(sum(
            (line["subtotal"] for line in prepared_lines),
            Decimal("0"),
        ))
        tax_total = money(sum(
            (line["tax_amount"] for line in prepared_lines),
            Decimal("0"),
        ))
        total_amount = money(subtotal + tax_total)
        if total_amount <= 0:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Supplier return amount must be greater than zero",
            )

        stock_balances: dict[UUID, Decimal] = {}
        for product_id in product_ids:
            stock_balances[product_id] = await _stock_balance(
                db,
                organization_id,
                product_id,
                receipt["warehouse_id"],
            )
        for line in prepared_lines:
            available = stock_balances[line["product_id"]]
            if line["quantity_returned"] > available:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        f"Insufficient stock in receipt warehouse for "
                        f"{line['product_name']}: available {available}"
                    ),
                )
            stock_balances[line["product_id"]] = (
                available - line["quantity_returned"]
            )
            line["balance_after"] = stock_balances[line["product_id"]]

        mapping_result = await db.execute(
            text("""
                SELECT inventory_account_id, accounts_payable_account_id,
                       input_tax_account_id
                  FROM organization_accounting_mappings
                 WHERE organization_id = :organization_id
                 FOR UPDATE
            """),
            {"organization_id": organization_id},
        )
        mapping = mapping_result.mappings().first()
        if (
            mapping is None
            or mapping["inventory_account_id"] is None
            or mapping["accounts_payable_account_id"] is None
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Configure inventory and accounts payable before returning goods",
            )
        if (
            mapping["inventory_account_id"] == mapping["accounts_payable_account_id"]
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Inventory and accounts payable must use different accounts",
            )
        if tax_total > 0 and mapping["input_tax_account_id"] is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Configure an input tax account before returning taxable goods",
            )
        if tax_total > 0 and mapping["input_tax_account_id"] in {
            mapping["inventory_account_id"],
            mapping["accounts_payable_account_id"],
        }:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Input tax must use a separate account",
            )

        account_expectations = {
            mapping["inventory_account_id"]: "asset",
            mapping["accounts_payable_account_id"]: "liability",
        }
        if tax_total > 0:
            account_expectations[mapping["input_tax_account_id"]] = "asset"
        account_ids = list(account_expectations)
        accounts_result = await db.execute(
            text("""
                SELECT id, account_class, is_active, is_postable
                  FROM chart_of_accounts
                 WHERE organization_id = :organization_id
                   AND id = ANY(:account_ids)
                 FOR UPDATE
            """),
            {"organization_id": organization_id, "account_ids": account_ids},
        )
        accounts = {
            row["id"]: dict(row)
            for row in accounts_result.mappings().all()
        }
        if set(accounts) != set(account_ids):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A supplier return account is missing from the organisation",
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
                    detail="Supplier return accounts must be active and postable",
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
                detail="An open accounting period is required to post a supplier return",
            )

        sequence_result = await db.execute(
            text("""
                UPDATE branches
                   SET next_supplier_return_number = next_supplier_return_number + 1,
                       next_journal_entry_number = next_journal_entry_number + 1
                 WHERE id = :branch_id
                   AND organization_id = :organization_id
                RETURNING code,
                          next_supplier_return_number - 1 AS return_sequence,
                          next_journal_entry_number - 1 AS journal_sequence
            """),
            {
                "branch_id": receipt["branch_id"],
                "organization_id": organization_id,
            },
        )
        branch = sequence_result.mappings().first()
        if branch is None:
            raise HTTPException(status_code=404, detail="Receipt branch not found")

        return_id = uuid4()
        journal_entry_id = uuid4()
        return_reference = (
            f"SRET-{branch['code']}-{int(branch['return_sequence']):08d}"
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
                    CURRENT_DATE, 'supplier_return', :source_id, :description, 'DZD',
                    'draft', :created_by
                )
            """),
            {
                "id": journal_entry_id,
                "organization_id": organization_id,
                "branch_id": receipt["branch_id"],
                "period_id": period_id,
                "entry_number": journal_number,
                "source_id": return_id,
                "description": f"Supplier return {return_reference}",
                "created_by": principal.user_id,
            },
        )

        journal_lines = [
            (
                mapping["accounts_payable_account_id"],
                total_amount,
                Decimal("0"),
                "Supplier payable credit",
            ),
            (
                mapping["inventory_account_id"],
                Decimal("0"),
                subtotal,
                "Inventory returned to supplier",
            ),
        ]
        if tax_total > 0:
            journal_lines.append((
                mapping["input_tax_account_id"],
                Decimal("0"),
                tax_total,
                "Reverse deductible input tax",
            ))

        for line_number, (account_id, debit, credit, memo) in enumerate(
            journal_lines,
            start=1,
        ):
            await db.execute(
                text("""
                    INSERT INTO journal_lines (
                        organization_id, journal_entry_id, account_id, line_number,
                        memo, debit, credit
                    )
                    VALUES (
                        :organization_id, :journal_entry_id, :account_id,
                        :line_number, :memo, :debit, :credit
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
                INSERT INTO supplier_returns (
                    id, organization_id, supplier_id, purchase_id, receipt_id,
                    branch_id, warehouse_id, return_reference, supplier_credit_note,
                    reason, idempotency_key, request_fingerprint, subtotal, tax_total,
                    total_amount, journal_entry_id, returned_by
                )
                VALUES (
                    :id, :organization_id, :supplier_id, :purchase_id, :receipt_id,
                    :branch_id, :warehouse_id, :return_reference, :supplier_credit_note,
                    :reason, :idempotency_key, :request_fingerprint, :subtotal, :tax_total,
                    :total_amount, :journal_entry_id, :returned_by
                )
            """),
            {
                "id": return_id,
                "organization_id": organization_id,
                "supplier_id": supplier_id,
                "purchase_id": receipt["purchase_id"],
                "receipt_id": payload.receipt_id,
                "branch_id": receipt["branch_id"],
                "warehouse_id": receipt["warehouse_id"],
                "return_reference": return_reference,
                "supplier_credit_note": payload.supplier_credit_note,
                "reason": payload.reason,
                "idempotency_key": idempotency_key,
                "request_fingerprint": fingerprint,
                "subtotal": subtotal,
                "tax_total": tax_total,
                "total_amount": total_amount,
                "journal_entry_id": journal_entry_id,
                "returned_by": principal.user_id,
            },
        )

        for line in prepared_lines:
            await db.execute(
                text("""
                    INSERT INTO supplier_return_items (
                        organization_id, supplier_return_id, receipt_id,
                        receipt_item_id, product_id, quantity_returned, unit_cost,
                        subtotal, tax_amount, total_amount
                    )
                    VALUES (
                        :organization_id, :supplier_return_id, :receipt_id,
                        :receipt_item_id, :product_id, :quantity_returned, :unit_cost,
                        :subtotal, :tax_amount, :total_amount
                    )
                """),
                {
                    "organization_id": organization_id,
                    "supplier_return_id": return_id,
                    "receipt_id": payload.receipt_id,
                    **{
                        key: line[key]
                        for key in (
                            "receipt_item_id",
                            "product_id",
                            "quantity_returned",
                            "unit_cost",
                            "subtotal",
                            "tax_amount",
                            "total_amount",
                        )
                    },
                },
            )
            await db.execute(
                text("""
                    INSERT INTO inventory_movements (
                        id, organization_id, product_id, warehouse_id, movement_type,
                        quantity_delta, unit_cost, source_type, source_id, idempotency_key,
                        created_by, reason, balance_after
                    )
                    VALUES (
                        :id, :organization_id, :product_id, :warehouse_id,
                        'transfer_out', :quantity_delta, :unit_cost,
                        'supplier_return', :source_id, :idempotency_key,
                        :created_by, :reason, :balance_after
                    )
                """),
                {
                    "id": uuid4(),
                    "organization_id": organization_id,
                    "product_id": line["product_id"],
                    "warehouse_id": receipt["warehouse_id"],
                    "quantity_delta": -line["quantity_returned"],
                    "unit_cost": line["unit_cost"],
                    "source_id": return_id,
                    "idempotency_key": (
                        f"supplier-return:{return_id}:{line['receipt_item_id']}"
                    ),
                    "created_by": principal.user_id,
                    "reason": payload.reason,
                    "balance_after": line["balance_after"],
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
        await _write_event(
            db,
            principal,
            return_id,
            supplier_id,
            payload.receipt_id,
            return_reference,
            total_amount,
            journal_entry_id,
        )
        await db.commit()
    except HTTPException:
        await db.rollback()
        raise
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Supplier return conflicts with stock, accounting or idempotency rules",
        ) from exc

    return await _return_detail(db, organization_id, return_id)
