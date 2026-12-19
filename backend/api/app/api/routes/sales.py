import hashlib
import json
from collections import defaultdict
from decimal import Decimal
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import Principal, require_permission
from app.core.database import get_db, set_tenant_context
from app.domain.accounting import JournalLineInput, validate_journal
from app.domain.money import money
from app.domain.sales import SaleLineInput, calculate_sale
from app.schemas.checkout import (
    SaleCheckoutLineResponse,
    SaleCheckoutPaymentResponse,
    SaleCheckoutRequest,
    SaleCheckoutResponse,
)

router = APIRouter(prefix="/sales", tags=["sales"])
DbSession = Annotated[AsyncSession, Depends(get_db)]
IdempotencyHeader = Annotated[
    str,
    Header(alias="Idempotency-Key", min_length=8, max_length=128),
]

PAYMENT_ACCOUNT_FIELD = {
    "cash": "cash_account_id",
    "bank_transfer": "bank_transfer_account_id",
    "tpe": "tpe_clearing_account_id",
}


def _request_fingerprint(payload: SaleCheckoutRequest) -> str:
    canonical = json.dumps(
        payload.model_dump(mode="json"),
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


async def _get_sale_response(
    db: AsyncSession,
    organization_id: UUID,
    sale_id: UUID,
) -> SaleCheckoutResponse:
    await set_tenant_context(db, organization_id)
    header_result = await db.execute(
        text("""
            SELECT sale.id, sale.receipt_number, sale.branch_id, sale.cash_session_id,
                   sale.warehouse_id, sale.status, sale.currency_code, sale.subtotal,
                   sale.discount_total, sale.tax_total, sale.total_amount, sale.total_cost,
                   sale.journal_entry_id, journal.entry_number AS journal_entry_number,
                   sale.created_at, sale.completed_at
              FROM sales AS sale
              JOIN journal_entries AS journal
                ON journal.id = sale.journal_entry_id
               AND journal.organization_id = sale.organization_id
             WHERE sale.id = :sale_id
               AND sale.organization_id = :organization_id
        """),
        {"sale_id": sale_id, "organization_id": organization_id},
    )
    header = header_result.mappings().first()
    if header is None:
        raise HTTPException(status_code=404, detail="Sale not found")

    item_result = await db.execute(
        text("""
            SELECT id, product_id, sku_snapshot AS sku, name_snapshot AS name,
                   quantity, unit_price, discount_amount, tax_rate_snapshot AS tax_rate,
                   tax_amount, unit_cost_snapshot AS unit_cost, line_total
              FROM sale_items
             WHERE sale_id = :sale_id AND organization_id = :organization_id
             ORDER BY id
        """),
        {"sale_id": sale_id, "organization_id": organization_id},
    )
    payment_result = await db.execute(
        text("""
            SELECT id, method, state, amount, provider_name, terminal_reference,
                   provider_transaction_reference
              FROM payments
             WHERE sale_id = :sale_id AND organization_id = :organization_id
             ORDER BY created_at, id
        """),
        {"sale_id": sale_id, "organization_id": organization_id},
    )

    return SaleCheckoutResponse(
        **dict(header),
        items=[
            SaleCheckoutLineResponse(**dict(row))
            for row in item_result.mappings().all()
        ],
        payments=[
            SaleCheckoutPaymentResponse(**dict(row))
            for row in payment_result.mappings().all()
        ],
    )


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


async def _stock_average_cost(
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
                     AND COUNT(*) FILTER (WHERE unit_cost IS NULL AND quantity_delta <> 0) = 0
                    THEN SUM(quantity_delta * unit_cost) / SUM(quantity_delta)
                    ELSE NULL
                END AS average_cost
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


async def _write_sale_event(
    db: AsyncSession,
    principal: Principal,
    sale_id: UUID,
    receipt_number: str,
    journal_entry_id: UUID,
    metadata: dict,
) -> None:
    await db.execute(
        text("""
            INSERT INTO audit_events
                (organization_id, actor_user_id, action, subject_type, subject_id, metadata)
            VALUES
                (:organization_id, :actor_user_id, 'sale.completed', 'sale', :subject_id,
                 CAST(:metadata AS jsonb))
        """),
        {
            "organization_id": principal.organization_id,
            "actor_user_id": principal.user_id,
            "subject_id": sale_id,
            "metadata": json.dumps({
                "receipt_number": receipt_number,
                "journal_entry_id": str(journal_entry_id),
                **metadata,
            }),
        },
    )
    await db.execute(
        text("""
            INSERT INTO outbox_events
                (organization_id, aggregate_type, aggregate_id, event_type, payload)
            VALUES
                (:organization_id, 'sale', :aggregate_id, 'SaleCompleted',
                 CAST(:payload AS jsonb))
        """),
        {
            "organization_id": principal.organization_id,
            "aggregate_id": sale_id,
            "payload": json.dumps({
                "organization_id": str(principal.organization_id),
                "sale_id": str(sale_id),
                "receipt_number": receipt_number,
                "journal_entry_id": str(journal_entry_id),
                **metadata,
            }),
        },
    )


@router.post(
    "/checkout",
    response_model=SaleCheckoutResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Complete a sale with stock and accounting postings",
)
async def checkout_sale(
    payload: SaleCheckoutRequest,
    idempotency_key: IdempotencyHeader,
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("sales:write"))],
):
    organization_id = principal.organization_id
    fingerprint = _request_fingerprint(payload)

    async def find_existing_sale():
        result = await db.execute(
            text("""
                SELECT id, request_fingerprint
                  FROM sales
                 WHERE organization_id = :organization_id
                   AND idempotency_key = :idempotency_key
            """),
            {
                "organization_id": organization_id,
                "idempotency_key": idempotency_key,
            },
        )
        return result.mappings().first()

    existing = await find_existing_sale()
    if existing is not None:
        if existing["request_fingerprint"] != fingerprint:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Idempotency key was already used with a different checkout request",
            )
        return await _get_sale_response(db, organization_id, existing["id"])

    session_result = await db.execute(
        text("""
            SELECT session.id, session.status, register.branch_id, register.id AS register_id
              FROM cash_sessions AS session
              JOIN cash_registers AS register
                ON register.id = session.register_id
               AND register.organization_id = session.organization_id
             WHERE session.id = :cash_session_id
               AND session.organization_id = :organization_id
             FOR UPDATE OF session
        """),
        {
            "cash_session_id": payload.cash_session_id,
            "organization_id": organization_id,
        },
    )
    cash_session = session_result.mappings().first()
    if cash_session is None:
        raise HTTPException(status_code=404, detail="Cash session not found")
    if cash_session["status"] != "open":
        raise HTTPException(status_code=409, detail="Cash session is not open")

    # Recheck after acquiring the session lock to make same-session retries deterministic.
    existing = await find_existing_sale()
    if existing is not None:
        if existing["request_fingerprint"] != fingerprint:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Idempotency key was already used with a different checkout request",
            )
        return await _get_sale_response(db, organization_id, existing["id"])

    product_ids = sorted({item.product_id for item in payload.items}, key=str)
    product_result = await db.execute(
        text("""
            SELECT product.id, product.sku, product.name, product.unit_code,
                   product.selling_price, product.cost_price, product.tax_rule_id,
                   tax_rule.code AS tax_code,
                   tax_rule.rate AS tax_rate
              FROM products AS product
              LEFT JOIN tax_rules AS tax_rule
                ON tax_rule.id = product.tax_rule_id
               AND tax_rule.organization_id = product.organization_id
               AND tax_rule.is_active = TRUE
               AND tax_rule.valid_from <= CURRENT_DATE
               AND (tax_rule.valid_until IS NULL OR tax_rule.valid_until >= CURRENT_DATE)
             WHERE product.organization_id = :organization_id
               AND product.id = ANY(:product_ids)
               AND product.is_active = TRUE
             ORDER BY product.id
             FOR UPDATE OF product
        """),
        {"organization_id": organization_id, "product_ids": product_ids},
    )
    product_rows = product_result.mappings().all()
    products = {row["id"]: dict(row) for row in product_rows}
    if set(products) != set(product_ids):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="One or more products are inactive or do not belong to this organisation",
        )

    for product in products.values():
        if product["tax_rule_id"] is not None and product["tax_rate"] is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"No active tax rule is effective for product {product['sku']}",
            )

    # Keep product-before-warehouse lock order consistent with inventory adjustments.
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
    if warehouse["branch_id"] != cash_session["branch_id"]:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The selected warehouse does not belong to the cashier register branch",
        )

    # Product locks serialize identical checkout retries even when different sessions are used.
    existing = await find_existing_sale()
    if existing is not None:
        if existing["request_fingerprint"] != fingerprint:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Idempotency key was already used with a different checkout request",
            )
        return await _get_sale_response(db, organization_id, existing["id"])

    organization_result = await db.execute(
        text("""
            SELECT allow_negative_stock
              FROM organizations
             WHERE id = :organization_id
        """),
        {"organization_id": organization_id},
    )
    allow_negative_stock = organization_result.scalar_one()

    quantities: dict[UUID, Decimal] = defaultdict(lambda: Decimal("0"))
    for item in payload.items:
        quantities[item.product_id] += item.quantity

    stock_before: dict[UUID, Decimal] = {}
    unit_costs: dict[UUID, Decimal] = {}
    for product_id in product_ids:
        balance = await _stock_balance(
            db, organization_id, product_id, payload.warehouse_id
        )
        stock_before[product_id] = balance
        if not allow_negative_stock and balance < quantities[product_id]:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Insufficient stock for SKU {products[product_id]['sku']}",
            )

        average_cost = await _stock_average_cost(
            db, organization_id, product_id, payload.warehouse_id
        )
        if average_cost is None and products[product_id]["cost_price"] is not None:
            average_cost = Decimal(products[product_id]["cost_price"]).quantize(
                Decimal("0.0001")
            )
        if average_cost is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"No verified cost basis exists for SKU {products[product_id]['sku']}",
            )
        unit_costs[product_id] = average_cost

    sale_lines = [
        SaleLineInput(
            product_id=str(item.product_id),
            quantity=item.quantity,
            unit_price=Decimal(products[item.product_id]["selling_price"]),
            discount_amount=item.discount_amount,
            tax_rate=(
                Decimal(products[item.product_id]["tax_rate"])
                if products[item.product_id]["tax_rate"] is not None
                else Decimal("0")
            ),
        )
        for item in payload.items
    ]
    try:
        totals = calculate_sale(sale_lines)
    except (TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    if totals.total_amount <= 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="A completed sale must have a positive total",
        )
    payment_total = money(sum((payment.amount for payment in payload.payments), Decimal("0")))
    if payment_total != totals.total_amount:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Payment amounts must equal the final sale total",
        )

    mapping_result = await db.execute(
        text("""
            SELECT cash_account_id, bank_transfer_account_id, tpe_clearing_account_id,
                   sales_revenue_account_id, output_tax_account_id, inventory_account_id,
                   cost_of_goods_sold_account_id
              FROM organization_accounting_mappings
             WHERE organization_id = :organization_id
             FOR UPDATE
        """),
        {"organization_id": organization_id},
    )
    mapping = mapping_result.mappings().first()
    if mapping is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Configure and review the organisation sale accounting map before checkout",
        )
    if totals.tax_total > 0 and mapping["output_tax_account_id"] is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Configure the output tax account before selling taxable products",
        )

    mapped_account_ids = {
        mapping["cash_account_id"],
        mapping["bank_transfer_account_id"],
        mapping["tpe_clearing_account_id"],
        mapping["sales_revenue_account_id"],
        mapping["inventory_account_id"],
        mapping["cost_of_goods_sold_account_id"],
    }
    if mapping["output_tax_account_id"] is not None:
        mapped_account_ids.add(mapping["output_tax_account_id"])
    mapped_result = await db.execute(
        text("""
            SELECT id, account_class, is_active, is_postable
              FROM chart_of_accounts
             WHERE organization_id = :organization_id
               AND id = ANY(:account_ids)
             FOR UPDATE
        """),
        {
            "organization_id": organization_id,
            "account_ids": list(mapped_account_ids),
        },
    )
    mapped_accounts = {row["id"]: dict(row) for row in mapped_result.mappings().all()}
    expected_account_classes = {
        mapping["cash_account_id"]: "asset",
        mapping["bank_transfer_account_id"]: "asset",
        mapping["tpe_clearing_account_id"]: "asset",
        mapping["sales_revenue_account_id"]: "income",
        mapping["inventory_account_id"]: "asset",
        mapping["cost_of_goods_sold_account_id"]: "expense",
    }
    if mapping["output_tax_account_id"] is not None:
        expected_account_classes[mapping["output_tax_account_id"]] = "liability"
    for account_id, expected_class in expected_account_classes.items():
        account = mapped_accounts.get(account_id)
        if (
            account is None
            or account["account_class"] != expected_class
            or not account["is_active"]
            or not account["is_postable"]
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "The organisation sale accounting map references an invalid "
                    "or inactive account"
                ),
            )

    period_result = await db.execute(
        text("""
            SELECT id
              FROM accounting_periods
             WHERE organization_id = :organization_id
               AND starts_on <= CURRENT_DATE
               AND ends_on >= CURRENT_DATE
               AND status = 'open'
             ORDER BY starts_on DESC
             LIMIT 1
             FOR UPDATE
        """),
        {"organization_id": organization_id},
    )
    accounting_period_id = period_result.scalar_one_or_none()
    if accounting_period_id is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Open an accounting period covering today's date before checkout",
        )

    branch_result = await db.execute(
        text("""
            UPDATE branches
               SET next_receipt_number = next_receipt_number + 1,
                   next_journal_entry_number = next_journal_entry_number + 1
             WHERE id = :branch_id
               AND organization_id = :organization_id
            RETURNING code,
                      next_receipt_number - 1 AS receipt_sequence,
                      next_journal_entry_number - 1 AS journal_sequence
        """),
        {
            "branch_id": cash_session["branch_id"],
            "organization_id": organization_id,
        },
    )
    branch = branch_result.mappings().first()
    if branch is None:
        raise HTTPException(status_code=404, detail="Branch not found")

    receipt_number = f"{branch['code']}-{int(branch['receipt_sequence']):08d}"
    journal_number = f"JRN-{branch['code']}-{int(branch['journal_sequence']):08d}"
    sale_id = uuid4()
    journal_entry_id = uuid4()
    cost_total = money(sum(
        (item.quantity * unit_costs[item.product_id] for item in payload.items),
        Decimal("0"),
    ))

    try:
        await db.execute(
            text("""
                INSERT INTO sales (
                    id, organization_id, branch_id, cash_session_id, warehouse_id,
                    receipt_number, status, currency_code, subtotal, discount_total,
                    tax_total, total_amount, total_cost, idempotency_key,
                    request_fingerprint, created_by
                )
                VALUES (
                    :id, :organization_id, :branch_id, :cash_session_id, :warehouse_id,
                    :receipt_number, 'draft', 'DZD', :subtotal, :discount_total,
                    :tax_total, :total_amount, :total_cost, :idempotency_key,
                    :request_fingerprint, :created_by
                )
            """),
            {
                "id": sale_id,
                "organization_id": organization_id,
                "branch_id": cash_session["branch_id"],
                "cash_session_id": payload.cash_session_id,
                "warehouse_id": payload.warehouse_id,
                "receipt_number": receipt_number,
                "subtotal": totals.subtotal,
                "discount_total": totals.discount_total,
                "tax_total": totals.tax_total,
                "total_amount": totals.total_amount,
                "total_cost": cost_total,
                "idempotency_key": idempotency_key,
                "request_fingerprint": fingerprint,
                "created_by": principal.user_id,
            },
        )

        for item, calculated in zip(payload.items, totals.lines, strict=True):
            product = products[item.product_id]
            await db.execute(
                text("""
                    INSERT INTO sale_items (
                        organization_id, sale_id, product_id, warehouse_id,
                        sku_snapshot, name_snapshot, unit_code_snapshot, quantity,
                        unit_price, discount_amount, tax_rate_snapshot, tax_code_snapshot,
                        tax_amount, unit_cost_snapshot, line_total
                    )
                    VALUES (
                        :organization_id, :sale_id, :product_id, :warehouse_id,
                        :sku, :name, :unit_code, :quantity,
                        :unit_price, :discount_amount, :tax_rate, :tax_code,
                        :tax_amount, :unit_cost, :line_total
                    )
                """),
                {
                    "organization_id": organization_id,
                    "sale_id": sale_id,
                    "product_id": item.product_id,
                    "warehouse_id": payload.warehouse_id,
                    "sku": product["sku"],
                    "name": product["name"],
                    "unit_code": product["unit_code"],
                    "quantity": item.quantity,
                    "unit_price": product["selling_price"],
                    "discount_amount": calculated.discount_amount,
                    "tax_rate": (
                        product["tax_rate"]
                        if product["tax_rate"] is not None
                        else Decimal("0")
                    ),
                    "tax_code": product["tax_code"],
                    "tax_amount": calculated.tax_amount,
                    "unit_cost": unit_costs[item.product_id],
                    "line_total": calculated.total_amount,
                },
            )

        for index, product_id in enumerate(product_ids, start=1):
            balance_after = stock_before[product_id] - quantities[product_id]
            await db.execute(
                text("""
                    INSERT INTO inventory_movements (
                        organization_id, product_id, warehouse_id, movement_type,
                        quantity_delta, unit_cost, source_type, source_id, idempotency_key,
                        created_by, device_id, reason, balance_after
                    )
                    VALUES (
                        :organization_id, :product_id, :warehouse_id, 'sale',
                        :quantity_delta, :unit_cost, 'sale', :sale_id, :idempotency_key,
                        :created_by, :device_id, :reason, :balance_after
                    )
                """),
                {
                    "organization_id": organization_id,
                    "product_id": product_id,
                    "warehouse_id": payload.warehouse_id,
                    "quantity_delta": -quantities[product_id],
                    "unit_cost": unit_costs[product_id],
                    "sale_id": sale_id,
                    "idempotency_key": f"sale:{sale_id}:product:{index}",
                    "created_by": principal.user_id,
                    "device_id": None,
                    "reason": f"Sale {receipt_number}",
                    "balance_after": balance_after,
                },
            )


        payment_account_totals: dict[UUID, Decimal] = defaultdict(lambda: Decimal("0"))
        for index, payment in enumerate(payload.payments, start=1):
            account_field = PAYMENT_ACCOUNT_FIELD[payment.method]
            account_id = mapping[account_field]
            payment_account_totals[account_id] += payment.amount
            await db.execute(
                text("""
                    INSERT INTO payments (
                        organization_id, sale_id, method, provider_name, terminal_reference,
                        provider_transaction_reference, state, amount, currency_code,
                        idempotency_key, captured_at, confirmation_mode, confirmed_by
                    )
                    VALUES (
                        :organization_id, :sale_id, :method, :provider_name, :terminal_reference,
                        :provider_transaction_reference, 'captured', :amount, 'DZD',
                        :idempotency_key, now(), 'manual', :confirmed_by
                    )
                """),
                {
                    "organization_id": organization_id,
                    "sale_id": sale_id,
                    "method": payment.method,
                    "provider_name": payment.provider_name,
                    "terminal_reference": payment.terminal_reference,
                    "provider_transaction_reference": payment.provider_transaction_reference,
                    "amount": payment.amount,
                    "idempotency_key": f"sale:{sale_id}:payment:{index}",
                    "confirmed_by": principal.user_id,
                },
            )

        await db.execute(
            text("""
                INSERT INTO journal_entries (
                    id, organization_id, branch_id, accounting_period_id, entry_number,
                    entry_date, source_type, source_id, description, currency_code,
                    status, created_by
                )
                VALUES (
                    :id, :organization_id, :branch_id, :accounting_period_id, :entry_number,
                    CURRENT_DATE, 'sale', :source_id, :description, 'DZD',
                    'draft', :created_by
                )
            """),
            {
                "id": journal_entry_id,
                "organization_id": organization_id,
                "branch_id": cash_session["branch_id"],
                "accounting_period_id": accounting_period_id,
                "entry_number": journal_number,
                "source_id": sale_id,
                "description": f"Sale {receipt_number}",
                "created_by": principal.user_id,
            },
        )

        journal_lines: list[tuple[UUID, Decimal, Decimal, str]] = []
        for account_id, amount in payment_account_totals.items():
            if amount > 0:
                journal_lines.append((account_id, amount, Decimal("0"), "Sale proceeds"))
        net_revenue = money(totals.subtotal - totals.discount_total)
        if net_revenue > 0:
            journal_lines.append((
                mapping["sales_revenue_account_id"],
                Decimal("0"),
                net_revenue,
                "Net sales revenue",
            ))
        if totals.tax_total > 0 and mapping["output_tax_account_id"] is not None:
            journal_lines.append((
                mapping["output_tax_account_id"],
                Decimal("0"),
                totals.tax_total,
                "Output tax",
            ))
        if cost_total > 0:
            journal_lines.append((
                mapping["cost_of_goods_sold_account_id"],
                cost_total,
                Decimal("0"),
                "Cost of goods sold",
            ))
            journal_lines.append((
                mapping["inventory_account_id"],
                Decimal("0"),
                cost_total,
                "Inventory relief",
            ))

        validate_journal([
            JournalLineInput(account_id=str(account_id), debit=debit, credit=credit)
            for account_id, debit, credit, _memo in journal_lines
        ])

        for line_number, (account_id, debit, credit, memo) in enumerate(journal_lines, start=1):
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
        await db.execute(
            text("""
                UPDATE sales
                   SET status = 'completed',
                       journal_entry_id = :journal_entry_id,
                       completed_at = now()
                 WHERE id = :sale_id AND organization_id = :organization_id
            """),
            {
                "journal_entry_id": journal_entry_id,
                "sale_id": sale_id,
                "organization_id": organization_id,
            },
        )

        await _write_sale_event(
            db,
            principal,
            sale_id,
            receipt_number,
            journal_entry_id,
            {
                "warehouse_id": str(payload.warehouse_id),
                "total_amount": str(totals.total_amount),
                "total_cost": str(cost_total),
                "item_count": len(payload.items),
            },
        )
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Checkout conflicts with an existing sale, receipt, stock or accounting record",
        ) from exc
    except ValueError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    return await _get_sale_response(db, organization_id, sale_id)


@router.get(
    "",
    response_model=list[SaleCheckoutResponse],
    summary="List recent completed sales",
)
async def list_sales(
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("sales:read"))],
):
    result = await db.execute(
        text("""
            SELECT id
              FROM sales
             WHERE organization_id = :organization_id
               AND status = 'completed'
             ORDER BY completed_at DESC
             LIMIT 50
        """),
        {"organization_id": principal.organization_id},
    )
    sale_ids = [row["id"] for row in result.mappings().all()]
    return [
        await _get_sale_response(db, principal.organization_id, sale_id)
        for sale_id in sale_ids
    ]


@router.get(
    "/{sale_id}",
    response_model=SaleCheckoutResponse,
    summary="Get completed sale and receipt details",
)
async def get_sale(
    sale_id: UUID,
    db: DbSession,
    principal: Annotated[Principal, Depends(require_permission("sales:read"))],
):
    return await _get_sale_response(db, principal.organization_id, sale_id)
