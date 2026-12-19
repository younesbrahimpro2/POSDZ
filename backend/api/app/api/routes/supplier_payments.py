import hashlib
import json
from decimal import Decimal
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api import dependencies
from app.api.routes.cash import _expected_cash_balance
from app.core.database import get_db
from app.domain.money import money
from app.schemas.supplier_payments import (
    SupplierPaymentAllocationResponse,
    SupplierPaymentCreateRequest,
    SupplierPaymentResponse,
    SupplierStatementPayment,
    SupplierStatementReceipt,
    SupplierStatementResponse,
    SupplierStatementReturn,
)

router = APIRouter(prefix="/purchases", tags=["supplier-settlements"])
DbSession = Annotated[AsyncSession, Depends(get_db)]
IdempotencyHeader = Annotated[
    str,
    Header(alias="Idempotency-Key", min_length=8, max_length=128),
]


def _supplier_receipt_outstanding(
    receipt_total: Decimal,
    returned_amount: Decimal,
    paid_amount: Decimal,
) -> Decimal:
    return money(receipt_total - returned_amount - paid_amount)


def _supplier_total_outstanding(
    total_receipts: Decimal,
    total_returns: Decimal,
    total_paid: Decimal,
) -> Decimal:
    return money(total_receipts - total_returns - total_paid)


def _fingerprint(payload: SupplierPaymentCreateRequest) -> str:
    data = {
        "branch_id": str(payload.branch_id),
        "payment_method": payload.payment_method,
        "cash_session_id": str(payload.cash_session_id) if payload.cash_session_id else None,
        "reference": payload.reference,
        "amount": str(payload.amount),
        "allocations": [
            {"receipt_id": str(item.receipt_id), "amount": str(item.amount)}
            for item in sorted(payload.allocations, key=lambda item: str(item.receipt_id))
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
    principal: dependencies.Principal,
    payment_id: UUID,
    supplier_id: UUID,
    payment_method: str,
    amount: Decimal,
    branch_id: UUID,
    journal_entry_id: UUID,
) -> None:
    payload = {
        "organization_id": str(principal.organization_id),
        "supplier_payment_id": str(payment_id),
        "supplier_id": str(supplier_id),
        "branch_id": str(branch_id),
        "payment_method": payment_method,
        "amount": str(amount),
        "journal_entry_id": str(journal_entry_id),
    }
    await db.execute(
        text("""
            INSERT INTO audit_events (
                organization_id, actor_user_id, action, subject_type, subject_id, metadata
            )
            VALUES (
                :organization_id, :actor_user_id, 'supplierpayment.recorded',
                'supplier_payment', :subject_id, CAST(:metadata AS jsonb)
            )
        """),
        {
            "organization_id": principal.organization_id,
            "actor_user_id": principal.user_id,
            "subject_id": payment_id,
            "metadata": json.dumps(payload),
        },
    )
    await db.execute(
        text("""
            INSERT INTO outbox_events (
                organization_id, aggregate_type, aggregate_id, event_type, payload
            )
            VALUES (
                :organization_id, 'supplier_payment', :aggregate_id,
                'SupplierPaymentRecorded', CAST(:payload AS jsonb)
            )
        """),
        {
            "organization_id": principal.organization_id,
            "aggregate_id": payment_id,
            "payload": json.dumps(payload),
        },
    )


async def _payment_detail(
    db: AsyncSession,
    organization_id: UUID,
    payment_id: UUID,
) -> SupplierPaymentResponse:
    result = await db.execute(
        text("""
            SELECT id, supplier_id, branch_id, payment_method, cash_session_id,
                   cash_movement_id, reference, amount, currency_code,
                   journal_entry_id, paid_at
              FROM supplier_payments
             WHERE id = :payment_id
               AND organization_id = :organization_id
        """),
        {"payment_id": payment_id, "organization_id": organization_id},
    )
    header = result.mappings().first()
    if header is None:
        raise HTTPException(status_code=404, detail="Supplier payment not found")

    allocations_result = await db.execute(
        text("""
            SELECT allocation.receipt_id, receipt.receipt_number, allocation.amount
              FROM supplier_payment_allocations AS allocation
              JOIN purchase_receipts AS receipt
                ON receipt.id = allocation.receipt_id
               AND receipt.supplier_id = allocation.supplier_id
               AND receipt.organization_id = allocation.organization_id
             WHERE allocation.payment_id = :payment_id
               AND allocation.organization_id = :organization_id
             ORDER BY receipt.receipt_number
        """),
        {"payment_id": payment_id, "organization_id": organization_id},
    )
    return SupplierPaymentResponse(
        **dict(header),
        allocations=[
            SupplierPaymentAllocationResponse(**dict(row))
            for row in allocations_result.mappings().all()
        ],
    )


@router.get(
    "/suppliers/{supplier_id}/statement",
    response_model=SupplierStatementResponse,
    summary="Read supplier receipts, returns, payments and payable balance",
)
async def get_supplier_statement(
    supplier_id: UUID,
    db: DbSession,
    principal: Annotated[
        dependencies.Principal,
        Depends(dependencies.require_permission("purchases:read")),
    ],
):
    organization_id = principal.organization_id
    supplier_result = await db.execute(
        text("""
            SELECT id, code, legal_name
              FROM suppliers
             WHERE id = :supplier_id
               AND organization_id = :organization_id
        """),
        {"supplier_id": supplier_id, "organization_id": organization_id},
    )
    supplier = supplier_result.mappings().first()
    if supplier is None:
        raise HTTPException(status_code=404, detail="Supplier not found")

    receipts_result = await db.execute(
        text("""
            SELECT receipt.id AS receipt_id, receipt.receipt_number,
                   receipt.purchase_id, receipt.branch_id, receipt.warehouse_id,
                   receipt.total_amount, receipt.created_at,
                   COALESCE((
                       SELECT SUM(allocation.amount)
                         FROM supplier_payment_allocations AS allocation
                        WHERE allocation.receipt_id = receipt.id
                          AND allocation.organization_id = receipt.organization_id
                   ), 0) AS paid_amount,
                   COALESCE((
                       SELECT SUM(supplier_return.total_amount)
                         FROM supplier_returns AS supplier_return
                        WHERE supplier_return.receipt_id = receipt.id
                          AND supplier_return.organization_id = receipt.organization_id
                   ), 0) AS returned_amount
              FROM purchase_receipts AS receipt
             WHERE receipt.organization_id = :organization_id
               AND receipt.supplier_id = :supplier_id
             ORDER BY receipt.created_at DESC, receipt.receipt_number DESC
        """),
        {"organization_id": organization_id, "supplier_id": supplier_id},
    )
    receipt_rows = receipts_result.mappings().all()
    receipts = []
    total_receipts = Decimal("0")
    total_paid = Decimal("0")
    total_returns = Decimal("0")
    for row in receipt_rows:
        total_amount = Decimal(row["total_amount"])
        paid_amount = Decimal(row["paid_amount"])
        returned_amount = Decimal(row["returned_amount"])
        receipts.append(SupplierStatementReceipt(
            receipt_id=row["receipt_id"],
            receipt_number=row["receipt_number"],
            purchase_id=row["purchase_id"],
            branch_id=row["branch_id"],
            warehouse_id=row["warehouse_id"],
            total_amount=total_amount,
            returned_amount=returned_amount,
            paid_amount=paid_amount,
            outstanding_amount=money(
                total_amount - returned_amount - paid_amount
            ),
            created_at=row["created_at"],
        ))
        total_receipts += total_amount
        total_paid += paid_amount
        total_returns += returned_amount

    returns_result = await db.execute(
        text("""
            SELECT supplier_return.id, supplier_return.receipt_id,
                   receipt.receipt_number, supplier_return.return_reference,
                   supplier_return.supplier_credit_note, supplier_return.reason,
                   supplier_return.total_amount, supplier_return.returned_at
              FROM supplier_returns AS supplier_return
              JOIN purchase_receipts AS receipt
                ON receipt.id = supplier_return.receipt_id
               AND receipt.organization_id = supplier_return.organization_id
             WHERE supplier_return.organization_id = :organization_id
               AND supplier_return.supplier_id = :supplier_id
             ORDER BY supplier_return.returned_at DESC, supplier_return.id DESC
        """),
        {"organization_id": organization_id, "supplier_id": supplier_id},
    )
    returns = [
        SupplierStatementReturn(**dict(row))
        for row in returns_result.mappings().all()
    ]

    payments_result = await db.execute(
        text("""
            SELECT id, branch_id, payment_method, reference, amount,
                   journal_entry_id, paid_at
              FROM supplier_payments
             WHERE organization_id = :organization_id
               AND supplier_id = :supplier_id
             ORDER BY paid_at DESC, id DESC
        """),
        {"organization_id": organization_id, "supplier_id": supplier_id},
    )
    payments = [
        SupplierStatementPayment(**dict(row))
        for row in payments_result.mappings().all()
    ]

    return SupplierStatementResponse(
        supplier_id=supplier["id"],
        code=supplier["code"],
        legal_name=supplier["legal_name"],
        total_receipts=money(total_receipts),
        total_returns=money(total_returns),
        total_paid=money(total_paid),
        outstanding_amount=money(total_receipts - total_returns - total_paid),
        receipts=receipts,
        returns=returns,
        payments=payments,
    )


@router.post(
    "/suppliers/{supplier_id}/payments",
    response_model=SupplierPaymentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record a supplier payment and allocate it to receipts",
)
async def create_supplier_payment(
    supplier_id: UUID,
    payload: SupplierPaymentCreateRequest,
    idempotency_key: IdempotencyHeader,
    db: DbSession,
    principal: Annotated[
        dependencies.Principal,
        Depends(dependencies.require_permission("purchases:settle")),
    ],
):
    organization_id = principal.organization_id
    permissions = dependencies.ROLE_PERMISSIONS.get(principal.role, frozenset())
    if (
        payload.payment_method == "cash"
        and "*" not in permissions
        and "cash:write" not in permissions
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cash supplier payments require cash-session permission",
        )

    fingerprint = _fingerprint(payload)
    await _lock_idempotency(db, organization_id, idempotency_key)

    existing_result = await db.execute(
        text("""
            SELECT id, request_fingerprint
              FROM supplier_payments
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
                detail="Idempotency key was already used for a different supplier payment",
            )
        return await _payment_detail(db, organization_id, existing["id"])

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

        supplier_balance_result = await db.execute(
            text("""
                SELECT
                    COALESCE((
                        SELECT SUM(receipt.total_amount)
                          FROM purchase_receipts AS receipt
                         WHERE receipt.organization_id = :organization_id
                           AND receipt.supplier_id = :supplier_id
                    ), 0) AS total_receipts,
                    COALESCE((
                        SELECT SUM(supplier_return.total_amount)
                          FROM supplier_returns AS supplier_return
                         WHERE supplier_return.organization_id = :organization_id
                           AND supplier_return.supplier_id = :supplier_id
                    ), 0) AS total_returns,
                    COALESCE((
                        SELECT SUM(allocation.amount)
                          FROM supplier_payment_allocations AS allocation
                         WHERE allocation.organization_id = :organization_id
                           AND allocation.supplier_id = :supplier_id
                    ), 0) AS total_paid
            """),
            {
                "organization_id": organization_id,
                "supplier_id": supplier_id,
            },
        )
        supplier_balance = supplier_balance_result.mappings().one()
        supplier_outstanding = _supplier_total_outstanding(
            Decimal(supplier_balance["total_receipts"]),
            Decimal(supplier_balance["total_returns"]),
            Decimal(supplier_balance["total_paid"]),
        )
        if payload.amount > supplier_outstanding:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "Payment exceeds the supplier's total outstanding balance "
                    "after returns and previous payments"
                ),
            )

        requested_allocations = {
            item.receipt_id: item.amount for item in payload.allocations
        }
        receipt_ids = sorted(requested_allocations, key=str)
        receipt_result = await db.execute(
            text("""
                SELECT id, supplier_id, branch_id, receipt_number, total_amount
                  FROM purchase_receipts
                 WHERE organization_id = :organization_id
                   AND supplier_id = :supplier_id
                   AND id = ANY(:receipt_ids)
                 ORDER BY id
                 FOR UPDATE
            """),
            {
                "organization_id": organization_id,
                "supplier_id": supplier_id,
                "receipt_ids": receipt_ids,
            },
        )
        receipt_rows = receipt_result.mappings().all()
        if len(receipt_rows) != len(receipt_ids):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="One or more receipts do not belong to this supplier",
            )

        branch_ids = {row["branch_id"] for row in receipt_rows}
        if branch_ids != {payload.branch_id}:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="All receipt allocations must belong to the selected branch",
            )

        paid_result = await db.execute(
            text("""
                SELECT receipt_id, SUM(amount) AS paid_amount
                  FROM supplier_payment_allocations
                 WHERE organization_id = :organization_id
                   AND receipt_id = ANY(:receipt_ids)
                 GROUP BY receipt_id
            """),
            {"organization_id": organization_id, "receipt_ids": receipt_ids},
        )
        paid_by_receipt = {
            row["receipt_id"]: Decimal(row["paid_amount"])
            for row in paid_result.mappings().all()
        }
        returned_result = await db.execute(
            text("""
                SELECT receipt_id, SUM(total_amount) AS returned_amount
                  FROM supplier_returns
                 WHERE organization_id = :organization_id
                   AND receipt_id = ANY(:receipt_ids)
                 GROUP BY receipt_id
            """),
            {"organization_id": organization_id, "receipt_ids": receipt_ids},
        )
        returned_by_receipt = {
            row["receipt_id"]: Decimal(row["returned_amount"])
            for row in returned_result.mappings().all()
        }
        for receipt in receipt_rows:
            already_paid = paid_by_receipt.get(receipt["id"], Decimal("0"))
            already_returned = returned_by_receipt.get(
                receipt["id"],
                Decimal("0"),
            )
            outstanding = _supplier_receipt_outstanding(
                Decimal(receipt["total_amount"]),
                already_returned,
                already_paid,
            )
            allocation = requested_allocations[receipt["id"]]
            if outstanding <= 0:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Receipt {receipt['receipt_number']} is already fully paid",
                )
            if allocation > outstanding:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        "Allocation exceeds the outstanding balance for receipt "
                        f"{receipt['receipt_number']}"
                    ),
                )

        mapping_result = await db.execute(
            text("""
                SELECT accounts_payable_account_id, cash_account_id, bank_transfer_account_id
                  FROM organization_accounting_mappings
                 WHERE organization_id = :organization_id
                 FOR UPDATE
            """),
            {"organization_id": organization_id},
        )
        mapping = mapping_result.mappings().first()
        asset_account_id = None
        if mapping is not None:
            asset_account_id = (
                mapping["cash_account_id"]
                if payload.payment_method == "cash"
                else mapping["bank_transfer_account_id"]
            )
        if (
            mapping is None
            or mapping["accounts_payable_account_id"] is None
            or asset_account_id is None
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Configure accounts payable and the selected settlement account first",
            )

        if mapping["accounts_payable_account_id"] == asset_account_id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Accounts payable and settlement asset must use different accounts",
            )

        account_ids = [mapping["accounts_payable_account_id"], asset_account_id]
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
        accounts = {row["id"]: dict(row) for row in accounts_result.mappings().all()}
        if set(accounts) != set(account_ids):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A settlement account is missing or belongs to another organisation",
            )
        expected_classes = {
            mapping["accounts_payable_account_id"]: "liability",
            asset_account_id: "asset",
        }
        for account_id, expected_class in expected_classes.items():
            account = accounts[account_id]
            if (
                account["account_class"] != expected_class
                or not account["is_active"]
                or not account["is_postable"]
            ):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        "A settlement account must be active and postable "
                        "with the correct class"
                    ),
                )

        cash_session_id = None
        cash_movement_id = None
        if payload.payment_method == "cash":
            session_result = await db.execute(
                text("""
                    SELECT session.id, session.status, register.branch_id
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
            if cash_session["branch_id"] != payload.branch_id:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Cash session and supplier payment must belong to the same branch",
                )

            available_cash = await _expected_cash_balance(
                db,
                organization_id,
                payload.cash_session_id,
            )
            if payload.amount > available_cash:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Supplier payment exceeds the available cash in this session",
                )
            cash_session_id = payload.cash_session_id
            cash_movement_id = uuid4()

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
                detail="An open accounting period is required to record a supplier payment",
            )

        sequence_result = await db.execute(
            text("""
                UPDATE branches
                   SET next_journal_entry_number = next_journal_entry_number + 1
                 WHERE id = :branch_id
                   AND organization_id = :organization_id
                RETURNING code, next_journal_entry_number - 1 AS journal_sequence
            """),
            {"branch_id": payload.branch_id, "organization_id": organization_id},
        )
        branch = sequence_result.mappings().first()
        if branch is None:
            raise HTTPException(status_code=404, detail="Branch not found")

        payment_id = uuid4()
        journal_entry_id = uuid4()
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
                    CURRENT_DATE, 'supplier_payment', :source_id, :description, 'DZD',
                    'draft', :created_by
                )
            """),
            {
                "id": journal_entry_id,
                "organization_id": organization_id,
                "branch_id": payload.branch_id,
                "period_id": period_id,
                "entry_number": journal_number,
                "source_id": payment_id,
                "description": f"Supplier payment {supplier['code']}",
                "created_by": principal.user_id,
            },
        )

        journal_lines = [
            (
                mapping["accounts_payable_account_id"],
                payload.amount,
                Decimal("0"),
                "Supplier payable settlement",
            ),
            (
                asset_account_id,
                Decimal("0"),
                payload.amount,
                "Supplier payment from cash" if payload.payment_method == "cash"
                else "Supplier bank transfer",
            ),
        ]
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

        if cash_session_id is not None and cash_movement_id is not None:
            await db.execute(
                text("""
                    INSERT INTO cash_movements (
                        id, organization_id, cash_session_id, movement_type, amount,
                        reason, reference, created_by, idempotency_key
                    )
                    VALUES (
                        :id, :organization_id, :cash_session_id, 'cash_out', :amount,
                        :reason, :reference, :created_by, :idempotency_key
                    )
                """),
                {
                    "id": cash_movement_id,
                    "organization_id": organization_id,
                    "cash_session_id": cash_session_id,
                    "amount": payload.amount,
                    "reason": f"Supplier payment to {supplier['legal_name']}",
                    "reference": payload.reference,
                    "created_by": principal.user_id,
                    "idempotency_key": f"supplier-payment:{payment_id}",
                },
            )

        await db.execute(
            text("""
                INSERT INTO supplier_payments (
                    id, organization_id, supplier_id, branch_id, payment_method,
                    cash_session_id, cash_movement_id, reference, amount, currency_code,
                    idempotency_key, request_fingerprint, journal_entry_id, paid_by
                )
                VALUES (
                    :id, :organization_id, :supplier_id, :branch_id, :payment_method,
                    :cash_session_id, :cash_movement_id, :reference, :amount, 'DZD',
                    :idempotency_key, :request_fingerprint, :journal_entry_id, :paid_by
                )
            """),
            {
                "id": payment_id,
                "organization_id": organization_id,
                "supplier_id": supplier_id,
                "branch_id": payload.branch_id,
                "payment_method": payload.payment_method,
                "cash_session_id": cash_session_id,
                "cash_movement_id": cash_movement_id,
                "reference": payload.reference,
                "amount": payload.amount,
                "idempotency_key": idempotency_key,
                "request_fingerprint": fingerprint,
                "journal_entry_id": journal_entry_id,
                "paid_by": principal.user_id,
            },
        )

        for allocation in payload.allocations:
            await db.execute(
                text("""
                    INSERT INTO supplier_payment_allocations (
                        organization_id, payment_id, supplier_id, receipt_id, amount
                    )
                    VALUES (
                        :organization_id, :payment_id, :supplier_id, :receipt_id, :amount
                    )
                """),
                {
                    "organization_id": organization_id,
                    "payment_id": payment_id,
                    "supplier_id": supplier_id,
                    "receipt_id": allocation.receipt_id,
                    "amount": allocation.amount,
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
            payment_id,
            supplier_id,
            payload.payment_method,
            payload.amount,
            payload.branch_id,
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
            detail="Supplier payment conflicts with an existing reference or idempotency key",
        ) from exc

    return await _payment_detail(db, organization_id, payment_id)
