-- Run this file as posdz_app after database/tests/seed_rls_smoke.sql.
-- The test identity must only see its own organisation.
BEGIN;
SELECT set_config('app.organization_id', '11111111-1111-4111-8111-111111111111', true);
SELECT set_config('app.user_id', 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa', true);

DO $$
BEGIN
    IF (SELECT count(*) FROM organizations) <> 1 THEN
        RAISE EXCEPTION 'RLS did not isolate organisations';
    END IF;

    IF (SELECT count(*) FROM users) <> 1 THEN
        RAISE EXCEPTION 'RLS did not isolate user identities';
    END IF;

    IF (SELECT count(*) FROM branches) <> 1 THEN
        RAISE EXCEPTION 'RLS did not isolate branches';
    END IF;

    IF (SELECT count(*) FROM products) <> 1 THEN
        RAISE EXCEPTION 'RLS did not isolate products';
    END IF;

    IF (SELECT count(*) FROM cash_registers) <> 1 THEN
        RAISE EXCEPTION 'RLS did not isolate cash registers';
    END IF;

    IF (SELECT count(*) FROM cash_sessions) <> 1 THEN
        RAISE EXCEPTION 'RLS did not isolate cash sessions';
    END IF;

    IF (SELECT count(*) FROM warehouses) <> 2 THEN
        RAISE EXCEPTION 'RLS did not isolate warehouses';
    END IF;

    IF (SELECT count(*) FROM chart_of_accounts) <> 8 THEN
        RAISE EXCEPTION 'RLS did not isolate chart-of-account entries';
    END IF;

    IF (SELECT count(*) FROM organization_accounting_mappings) <> 1 THEN
        RAISE EXCEPTION 'RLS did not isolate accounting mappings';
    END IF;
    IF (SELECT count(*) FROM suppliers) <> 1 THEN
        RAISE EXCEPTION 'RLS did not isolate suppliers';
    END IF;

    IF (SELECT count(*) FROM purchases) <> 1 THEN
        RAISE EXCEPTION 'RLS did not isolate purchase orders';
    END IF;

    IF (SELECT count(*) FROM purchase_items) <> 1 THEN
        RAISE EXCEPTION 'RLS did not isolate purchase items';
    END IF;

    IF (SELECT count(*) FROM purchase_receipts) <> 1 THEN
        RAISE EXCEPTION 'RLS did not isolate purchase receipts';
    END IF;

    IF (SELECT count(*) FROM purchase_receipt_items) <> 1 THEN
        RAISE EXCEPTION 'RLS did not isolate purchase receipt items';
    END IF;

    IF (SELECT count(*) FROM supplier_payments) <> 1 THEN
        RAISE EXCEPTION 'RLS did not isolate supplier payments';
    END IF;

    IF (SELECT count(*) FROM supplier_payment_allocations) <> 1 THEN
        RAISE EXCEPTION 'RLS did not isolate supplier payment allocations';
    END IF;

    IF (SELECT count(*) FROM stock_transfers) <> 1 THEN
        RAISE EXCEPTION 'RLS did not isolate stock transfers';
    END IF;

    IF (SELECT count(*) FROM stock_transfer_items) <> 1 THEN
        RAISE EXCEPTION 'RLS did not isolate stock transfer items';
    END IF;

    IF (SELECT count(*) FROM supplier_returns) <> 1 THEN
        RAISE EXCEPTION 'RLS did not isolate supplier returns';
    END IF;

    IF (SELECT count(*) FROM supplier_return_items) <> 1 THEN
        RAISE EXCEPTION 'RLS did not isolate supplier return items';
    END IF;

    IF EXISTS (
        SELECT 1 FROM memberships
         WHERE organization_id <> '11111111-1111-4111-8111-111111111111'
    ) THEN
        RAISE EXCEPTION 'Cross-tenant membership rows are visible';
    END IF;
END;
$$;

INSERT INTO inventory_movements (
    organization_id, product_id, warehouse_id, movement_type, quantity_delta,
    unit_cost, source_type, source_id, idempotency_key, created_by, reason, balance_after
)
VALUES (
    '11111111-1111-4111-8111-111111111111',
    '11111111-1111-4111-8111-111111111114',
    '11111111-1111-4111-8111-111111111117',
    'count_adjustment', 4.250, 12.5000, 'manual_adjustment',
    '11111111-1111-4111-8111-111111111118',
    'rls-smoke-stock-adjust-a',
    'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
    'Initial physical count', 4.250
);

DO $stock$
BEGIN
    IF (SELECT count(*) FROM inventory_movements) <> 1 THEN
        RAISE EXCEPTION 'Stock adjustment was not recorded';
    END IF;

    IF (
        SELECT quantity_on_hand FROM inventory_balances
         WHERE product_id = '11111111-1111-4111-8111-111111111114'
           AND warehouse_id = '11111111-1111-4111-8111-111111111117'
    ) <> 4.250 THEN
        RAISE EXCEPTION 'Inventory ledger balance did not reconcile';
    END IF;

    BEGIN
        INSERT INTO inventory_movements (
            organization_id, product_id, warehouse_id, movement_type, quantity_delta,
            source_type, source_id, idempotency_key, reason, balance_after
        )
        VALUES (
            '11111111-1111-4111-8111-111111111111',
            '11111111-1111-4111-8111-111111111114',
            '11111111-1111-4111-8111-111111111117',
            'count_adjustment', 4.250, 'manual_adjustment',
            '11111111-1111-4111-8111-111111111119',
            'rls-smoke-stock-adjust-a',
            'Duplicate adjustment', 8.500
        );
        RAISE EXCEPTION 'Duplicate stock idempotency key should have been rejected';
    EXCEPTION WHEN unique_violation THEN
        NULL;
    END;

    BEGIN
        UPDATE inventory_movements
           SET reason = 'Should not be allowed'
         WHERE idempotency_key = 'rls-smoke-stock-adjust-a';
        RAISE EXCEPTION 'Inventory history mutation should have been rejected';
    EXCEPTION WHEN check_violation OR insufficient_privilege THEN
        NULL;
    END;
END;
$stock$;
INSERT INTO cash_movements (
    organization_id, cash_session_id, movement_type, amount, reason,
    created_by, idempotency_key
)
VALUES (
    '11111111-1111-4111-8111-111111111111',
    '11111111-1111-4111-8111-111111111116',
    'cash_in', 15.00, 'RLS smoke test',
    'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
    'rls-smoke-cash-in-a'
);

DO $$
BEGIN
    IF (SELECT count(*) FROM cash_movements) <> 1 THEN
        RAISE EXCEPTION 'Cash movement was not recorded';
    END IF;

    IF (
        SELECT session.opening_amount
               + COALESCE(SUM(
                   CASE movement.movement_type
                       WHEN 'cash_in' THEN movement.amount
                       WHEN 'float' THEN movement.amount
                       WHEN 'cash_out' THEN -movement.amount
                       WHEN 'cash_drop' THEN -movement.amount
                   END
               ), 0)
          FROM cash_sessions AS session
          LEFT JOIN cash_movements AS movement
            ON movement.cash_session_id = session.id
           AND movement.organization_id = session.organization_id
         WHERE session.id = '11111111-1111-4111-8111-111111111116'
         GROUP BY session.opening_amount
    ) <> 115.00 THEN
        RAISE EXCEPTION 'Expected cash session balance did not reconcile';
    END IF;

    BEGIN
        INSERT INTO cash_movements (
            organization_id, cash_session_id, movement_type, amount, reason,
            created_by, idempotency_key
        )
        VALUES (
            '11111111-1111-4111-8111-111111111111',
            '11111111-1111-4111-8111-111111111116',
            'cash_in', 15.00, 'Duplicate smoke test',
            'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
            'rls-smoke-cash-in-a'
        );
        RAISE EXCEPTION 'Duplicate cash idempotency key should have been rejected';
    EXCEPTION WHEN unique_violation THEN
        NULL;
    END;

    BEGIN
        UPDATE cash_movements
           SET reason = 'Should not be allowed'
         WHERE idempotency_key = 'rls-smoke-cash-in-a';
        RAISE EXCEPTION 'Cash movement history mutation should have been rejected';
    EXCEPTION WHEN check_violation OR insufficient_privilege THEN
        NULL;
    END;
END;
$$;

UPDATE cash_sessions
   SET status = 'closed',
       counted_closing_amount = 115.00,
       expected_closing_amount = 115.00,
       closed_by = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
       closed_at = now()
 WHERE id = '11111111-1111-4111-8111-111111111116';

UPDATE products
   SET selling_price = 12.50
 WHERE id = '11111111-1111-4111-8111-111111111114';

DO $$
BEGIN
    IF (SELECT count(*) FROM product_price_history) <> 1 THEN
        RAISE EXCEPTION 'Product price change was not recorded';
    END IF;

    IF (
        SELECT changed_by FROM product_price_history
         LIMIT 1
    ) <> 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'::UUID THEN
        RAISE EXCEPTION 'Price history did not retain the acting user';
    END IF;

    BEGIN
        UPDATE product_price_history SET new_price = 999 WHERE product_id =
            '11111111-1111-4111-8111-111111111114';
        RAISE EXCEPTION 'Price history mutation should have been rejected';
    EXCEPTION WHEN check_violation OR insufficient_privilege THEN
        NULL;
    END;
END;
$$;

-- Complete one sale and prove its linked financial/stock records become immutable.
INSERT INTO accounting_periods (
    id, organization_id, name, starts_on, ends_on
)
VALUES (
    '11111111-1111-4111-8111-111111114001',
    '11111111-1111-4111-8111-111111111111',
    'RLS smoke period',
    DATE '2026-01-01',
    DATE '2027-12-31'
);

INSERT INTO journal_entries (
    id, organization_id, branch_id, accounting_period_id, entry_number,
    entry_date, source_type, source_id, description, currency_code, status, created_by
)
VALUES (
    '11111111-1111-4111-8111-111111114002',
    '11111111-1111-4111-8111-111111111111',
    '11111111-1111-4111-8111-111111111112',
    '11111111-1111-4111-8111-111111114001',
    'SMOKE-JRN-0001',
    CURRENT_DATE,
    'sale',
    '11111111-1111-4111-8111-111111114003',
    'RLS smoke completed sale',
    'DZD',
    'draft',
    'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'
);

INSERT INTO sales (
    id, organization_id, branch_id, cash_session_id, warehouse_id,
    receipt_number, status, currency_code, subtotal, discount_total, tax_total,
    total_amount, total_cost, idempotency_key, request_fingerprint,
    created_by, journal_entry_id
)
VALUES (
    '11111111-1111-4111-8111-111111114003',
    '11111111-1111-4111-8111-111111111111',
    '11111111-1111-4111-8111-111111111112',
    '11111111-1111-4111-8111-111111111116',
    '11111111-1111-4111-8111-111111111117',
    'MAIN-00000001',
    'draft',
    'DZD',
    100.00,
    0.00,
    0.00,
    100.00,
    50.00,
    'rls-smoke-sale-a',
    repeat('a', 64),
    'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
    '11111111-1111-4111-8111-111111114002'
);

INSERT INTO sale_items (
    organization_id, sale_id, product_id, warehouse_id,
    sku_snapshot, name_snapshot, unit_code_snapshot, quantity,
    unit_price, discount_amount, tax_rate_snapshot, tax_code_snapshot,
    tax_amount, unit_cost_snapshot, line_total
)
VALUES (
    '11111111-1111-4111-8111-111111111111',
    '11111111-1111-4111-8111-111111114003',
    '11111111-1111-4111-8111-111111111114',
    '11111111-1111-4111-8111-111111111117',
    'RLS-A-1',
    'Product A',
    'unit',
    1.000,
    100.00,
    0.00,
    0.000000,
    NULL,
    0.00,
    50.0000,
    100.00
);

INSERT INTO payments (
    organization_id, sale_id, method, state, amount, currency_code,
    idempotency_key, confirmation_mode, confirmed_by
)
VALUES (
    '11111111-1111-4111-8111-111111111111',
    '11111111-1111-4111-8111-111111114003',
    'cash',
    'captured',
    100.00,
    'DZD',
    'rls-smoke-sale-a-payment-1',
    'manual',
    'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'
);

INSERT INTO inventory_movements (
    organization_id, product_id, warehouse_id, movement_type,
    quantity_delta, unit_cost, source_type, source_id, idempotency_key,
    created_by, reason, balance_after
)
VALUES (
    '11111111-1111-4111-8111-111111111111',
    '11111111-1111-4111-8111-111111111114',
    '11111111-1111-4111-8111-111111111117',
    'sale',
    -1.000,
    50.0000,
    'sale',
    '11111111-1111-4111-8111-111111114003',
    'rls-smoke-sale-a-stock-1',
    'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
    'RLS smoke sale',
    3.250
);

INSERT INTO journal_lines (
    organization_id, journal_entry_id, account_id, line_number, memo, debit, credit
)
VALUES
    (
        '11111111-1111-4111-8111-111111111111',
        '11111111-1111-4111-8111-111111114002',
        '11111111-1111-4111-8111-111111112001',
        1,
        'Cash received',
        100.00,
        0.00
    ),
    (
        '11111111-1111-4111-8111-111111111111',
        '11111111-1111-4111-8111-111111114002',
        '11111111-1111-4111-8111-111111112004',
        2,
        'Sales revenue',
        0.00,
        100.00
    );

UPDATE journal_entries
   SET status = 'posted',
       posted_by = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
       posted_at = now()
 WHERE id = '11111111-1111-4111-8111-111111114002';

SET CONSTRAINTS journal_entries_must_balance IMMEDIATE;
SET CONSTRAINTS journal_entries_must_balance DEFERRED;

UPDATE sales
   SET status = 'completed',
       completed_at = now()
 WHERE id = '11111111-1111-4111-8111-111111114003';

DO $sale$
BEGIN
    BEGIN
        UPDATE sales
           SET total_amount = 999.00
         WHERE id = '11111111-1111-4111-8111-111111114003';
        RAISE EXCEPTION 'Completed sale header should be immutable';
    EXCEPTION WHEN check_violation THEN
        NULL;
    END;

    BEGIN
        UPDATE sale_items
           SET unit_price = 999.00
         WHERE sale_id = '11111111-1111-4111-8111-111111114003';
        RAISE EXCEPTION 'Completed sale items should be immutable';
    EXCEPTION WHEN check_violation THEN
        NULL;
    END;

    BEGIN
        UPDATE payments
           SET amount = 999.00
         WHERE sale_id = '11111111-1111-4111-8111-111111114003';
        RAISE EXCEPTION 'Completed sale payments should be immutable';
    EXCEPTION WHEN check_violation THEN
        NULL;
    END;

    IF (SELECT status FROM sales
         WHERE id = '11111111-1111-4111-8111-111111114003') <> 'completed' THEN
        RAISE EXCEPTION 'Sale did not reach completed state';
    END IF;

    IF (SELECT total_amount FROM sales
         WHERE id = '11111111-1111-4111-8111-111111114003') <> 100.00 THEN
        RAISE EXCEPTION 'Completed sale total was mutated';
    END IF;
END;
$sale$;



DO $purchase$
BEGIN
    BEGIN
        UPDATE purchase_receipts
           SET supplier_delivery_note = 'Should not be allowed'
         WHERE id = '11111111-1111-4111-8111-111111115006';
        RAISE EXCEPTION 'Purchase receipt history should be immutable';
    EXCEPTION WHEN check_violation OR insufficient_privilege THEN
        NULL;
    END;

    BEGIN
        UPDATE purchase_receipt_items
           SET quantity_received = 2.000
         WHERE id = '11111111-1111-4111-8111-111111115007';
        RAISE EXCEPTION 'Purchase receipt lines should be immutable';
    EXCEPTION WHEN check_violation OR insufficient_privilege THEN
        NULL;
    END;
END;
$purchase$;



DO $supplier_payment$
BEGIN
    BEGIN
        UPDATE supplier_payments
           SET reference = 'Should not be allowed'
         WHERE id = '11111111-1111-4111-8111-111111115008';
        RAISE EXCEPTION 'Supplier payment history should be immutable';
    EXCEPTION WHEN check_violation OR insufficient_privilege THEN
        NULL;
    END;

    BEGIN
        UPDATE supplier_payment_allocations
           SET amount = 1.00
         WHERE payment_id = '11111111-1111-4111-8111-111111115008';
        RAISE EXCEPTION 'Supplier payment allocations should be immutable';
    EXCEPTION WHEN check_violation OR insufficient_privilege THEN
        NULL;
    END;
END;
$supplier_payment$;



DO $stock_transfer$
BEGIN
    BEGIN
        UPDATE stock_transfers
           SET note = 'Should not be allowed'
         WHERE id = '11111111-1111-4111-8111-111111115011';
        RAISE EXCEPTION 'Stock transfer history should be immutable';
    EXCEPTION WHEN check_violation OR insufficient_privilege THEN
        NULL;
    END;

    BEGIN
        UPDATE stock_transfer_items
           SET quantity = 2.000
         WHERE id = '11111111-1111-4111-8111-111111115012';
        RAISE EXCEPTION 'Stock transfer line history should be immutable';
    EXCEPTION WHEN check_violation OR insufficient_privilege THEN
        NULL;
    END;
END;
$stock_transfer$;



DO $supplier_return$
BEGIN
    BEGIN
        UPDATE supplier_returns
           SET reason = 'Should not be allowed'
         WHERE id = '11111111-1111-4111-8111-111111115014';
        RAISE EXCEPTION 'Supplier return history should be immutable';
    EXCEPTION WHEN check_violation OR insufficient_privilege THEN
        NULL;
    END;

    BEGIN
        UPDATE supplier_return_items
           SET quantity_returned = 0.750
         WHERE id = '11111111-1111-4111-8111-111111115015';
        RAISE EXCEPTION 'Supplier return line history should be immutable';
    EXCEPTION WHEN check_violation OR insufficient_privilege THEN
        NULL;
    END;
END;
$supplier_return$;

ROLLBACK;
