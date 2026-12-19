-- POSDZ runtime role grants and global-user tenant visibility, migration 0003.
-- The posdz_app role is provisioned by the local database bootstrap script or deployment tooling.
-- Apply using the database owner/migration role.

ALTER TABLE users ENABLE ROW LEVEL SECURITY;
ALTER TABLE users FORCE ROW LEVEL SECURITY;

CREATE POLICY user_organization_scope ON users
    USING (
        id = NULLIF(current_setting('app.user_id', true), '')::UUID
        OR EXISTS (
            SELECT 1
              FROM memberships AS membership
             WHERE membership.user_id = users.id
               AND membership.organization_id =
                   NULLIF(current_setting('app.organization_id', true), '')::UUID
        )
    )
    WITH CHECK (
        id = NULLIF(current_setting('app.user_id', true), '')::UUID
        OR EXISTS (
            SELECT 1
              FROM memberships AS membership
             WHERE membership.user_id = users.id
               AND membership.organization_id =
                   NULLIF(current_setting('app.organization_id', true), '')::UUID
        )
    );

GRANT CONNECT ON DATABASE posdz TO posdz_app;
GRANT USAGE ON SCHEMA public TO posdz_app;

GRANT SELECT, INSERT, UPDATE ON
    organizations, users, branches, memberships,
    product_categories, tax_rules, products, warehouses,
    cash_registers, cash_sessions, cash_movements,
    sales, sale_items, payments, suppliers, purchases, purchase_items,
    accounting_periods, chart_of_accounts, journal_entries, journal_lines,
    user_sessions, outbox_events, inbox_events, device_nodes
TO posdz_app;

GRANT SELECT, INSERT ON inventory_movements, audit_events TO posdz_app;
GRANT SELECT ON inventory_balances TO posdz_app;

-- No DELETE grant is issued for any financial or audit table. Product and master
-- data are deactivated/archived rather than physically deleted in normal workflows.
