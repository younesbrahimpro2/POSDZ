-- CI-only fixture data. Run as the database owner before tenant_rls_smoke.sql.
INSERT INTO organizations (id, legal_name)
VALUES
    ('11111111-1111-4111-8111-111111111111', 'POSDZ RLS Test Organisation A'),
    ('22222222-2222-4222-8222-222222222222', 'POSDZ RLS Test Organisation B');

INSERT INTO users (id, email, full_name, password_hash)
VALUES
    ('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa', 'rls-a@example.test', 'RLS A', 'not-a-login-hash'),
    ('bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb', 'rls-b@example.test', 'RLS B', 'not-a-login-hash');

INSERT INTO branches (id, organization_id, code, name)
VALUES
    ('11111111-1111-4111-8111-111111111112', '11111111-1111-4111-8111-111111111111', 'MAIN', 'Main A'),
    ('22222222-2222-4222-8222-222222222223', '22222222-2222-4222-8222-222222222222', 'MAIN', 'Main B');

INSERT INTO memberships (id, organization_id, user_id, role)
VALUES
    ('11111111-1111-4111-8111-111111111113', '11111111-1111-4111-8111-111111111111', 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa', 'owner'),
    ('22222222-2222-4222-8222-222222222224', '22222222-2222-4222-8222-222222222222', 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb', 'owner');

INSERT INTO products (id, organization_id, sku, name, selling_price)
VALUES
    ('11111111-1111-4111-8111-111111111114', '11111111-1111-4111-8111-111111111111', 'RLS-A-1', 'Product A', 10.00),
    ('22222222-2222-4222-8222-222222222225', '22222222-2222-4222-8222-222222222222', 'RLS-B-1', 'Product B', 20.00);

INSERT INTO cash_registers (id, organization_id, branch_id, code, name)
VALUES
    ('11111111-1111-4111-8111-111111111115', '11111111-1111-4111-8111-111111111111', '11111111-1111-4111-8111-111111111112', 'REG-A', 'Register A'),
    ('22222222-2222-4222-8222-222222222226', '22222222-2222-4222-8222-222222222222', '22222222-2222-4222-8222-222222222223', 'REG-B', 'Register B');

INSERT INTO cash_sessions (
    id, organization_id, register_id, opened_by, opening_amount, idempotency_key
)
VALUES
    ('11111111-1111-4111-8111-111111111116', '11111111-1111-4111-8111-111111111111', '11111111-1111-4111-8111-111111111115', 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa', 100.00, 'rls-smoke-open-a'),
    ('22222222-2222-4222-8222-222222222227', '22222222-2222-4222-8222-222222222222', '22222222-2222-4222-8222-222222222226', 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb', 200.00, 'rls-smoke-open-b');

INSERT INTO warehouses (id, organization_id, branch_id, code, name)
VALUES
    ('11111111-1111-4111-8111-111111111117', '11111111-1111-4111-8111-111111111111', '11111111-1111-4111-8111-111111111112', 'WH-A', 'Warehouse A'),
    ('22222222-2222-4222-8222-222222222228', '22222222-2222-4222-8222-222222222222', '22222222-2222-4222-8222-222222222223', 'WH-B', 'Warehouse B');
