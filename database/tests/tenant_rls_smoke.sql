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

    IF EXISTS (
        SELECT 1 FROM memberships
         WHERE organization_id <> '11111111-1111-4111-8111-111111111111'
    ) THEN
        RAISE EXCEPTION 'Cross-tenant membership rows are visible';
    END IF;
END;
$$;
ROLLBACK;
