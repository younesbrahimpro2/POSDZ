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

    IF EXISTS (
        SELECT 1 FROM memberships
         WHERE organization_id <> '11111111-1111-4111-8111-111111111111'
    ) THEN
        RAISE EXCEPTION 'Cross-tenant membership rows are visible';
    END IF;
END;
$$;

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
