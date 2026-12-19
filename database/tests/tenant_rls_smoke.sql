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

    IF (SELECT count(*) FROM warehouses) <> 1 THEN
        RAISE EXCEPTION 'RLS did not isolate warehouses';
    END IF;

    IF (SELECT count(*) FROM chart_of_accounts) <> 7 THEN
        RAISE EXCEPTION 'RLS did not isolate chart-of-account entries';
    END IF;

    IF (SELECT count(*) FROM organization_accounting_mappings) <> 1 THEN
        RAISE EXCEPTION 'RLS did not isolate accounting mappings';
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
ROLLBACK;
