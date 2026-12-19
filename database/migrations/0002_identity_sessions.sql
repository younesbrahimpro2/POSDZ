-- POSDZ identity sessions, migration 0002.
-- Apply after 0001 using a dedicated migration identity.
-- The API sets app.organization_id locally only after token verification.

CREATE TABLE user_sessions (
    id UUID PRIMARY KEY,
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE RESTRICT,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    refresh_token_hash CHAR(64) NOT NULL,
    refresh_expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    revoked_at TIMESTAMPTZ,
    revoke_reason TEXT,
    FOREIGN KEY (organization_id, user_id)
        REFERENCES memberships(organization_id, user_id) ON DELETE RESTRICT,
    UNIQUE (id, organization_id),
    UNIQUE (refresh_token_hash)
);

CREATE INDEX user_sessions_active_user_idx
    ON user_sessions (organization_id, user_id, refresh_expires_at)
    WHERE revoked_at IS NULL;

ALTER TABLE user_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE user_sessions FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON user_sessions
    USING (organization_id = NULLIF(current_setting('app.organization_id', true), '')::UUID)
    WITH CHECK (organization_id = NULLIF(current_setting('app.organization_id', true), '')::UUID);

-- Force RLS for tenant-owned data. Superusers and BYPASSRLS roles remain privileged;
-- application credentials must be dedicated non-owner roles without BYPASSRLS.
DO $$
DECLARE
    table_name TEXT;
BEGIN
    FOREACH table_name IN ARRAY ARRAY[
        'organizations', 'branches', 'memberships', 'product_categories', 'tax_rules',
        'products', 'warehouses', 'inventory_movements', 'cash_registers',
        'cash_sessions', 'cash_movements', 'sales', 'sale_items', 'payments',
        'suppliers', 'purchases', 'purchase_items', 'accounting_periods',
        'chart_of_accounts', 'journal_entries', 'journal_lines', 'outbox_events',
        'inbox_events', 'device_nodes', 'audit_events'
    ]
    LOOP
        EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', table_name);
    END LOOP;
END;
$$;
