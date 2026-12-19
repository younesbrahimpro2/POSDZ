-- POSDZ core schema, migration 0001.
-- Apply with a dedicated migration role, never the application runtime role.
CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE organizations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    legal_name TEXT NOT NULL,
    trading_name TEXT,
    registration_number TEXT,
    country_code CHAR(2) NOT NULL DEFAULT 'DZ' CHECK (country_code = 'DZ'),
    base_currency CHAR(3) NOT NULL DEFAULT 'DZD' CHECK (base_currency = 'DZD'),
    accounting_profile TEXT NOT NULL DEFAULT 'scf'
        CHECK (accounting_profile IN ('scf', 'simplified', 'custom')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email TEXT NOT NULL,
    full_name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX users_email_lower_uidx ON users (lower(email));

CREATE TABLE branches (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE RESTRICT,
    code TEXT NOT NULL,
    name TEXT NOT NULL,
    timezone TEXT NOT NULL DEFAULT 'Africa/Algiers',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (organization_id, code),
    UNIQUE (id, organization_id)
);

CREATE TABLE memberships (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE RESTRICT,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    role TEXT NOT NULL CHECK (role IN ('owner', 'admin', 'manager', 'cashier', 'stock_manager', 'accountant', 'viewer')),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (organization_id, user_id),
    UNIQUE (id, organization_id)
);

CREATE TABLE product_categories (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE RESTRICT,
    parent_id UUID,
    name TEXT NOT NULL,
    code TEXT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (id, organization_id),
    UNIQUE (organization_id, code),
    FOREIGN KEY (parent_id, organization_id)
        REFERENCES product_categories(id, organization_id) ON DELETE RESTRICT
);

CREATE TABLE tax_rules (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE RESTRICT,
    code TEXT NOT NULL,
    label TEXT NOT NULL,
    rate NUMERIC(9, 6) NOT NULL CHECK (rate >= 0 AND rate <= 1),
    valid_from DATE NOT NULL,
    valid_until DATE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    CHECK (valid_until IS NULL OR valid_until >= valid_from),
    UNIQUE (id, organization_id),
    UNIQUE (organization_id, code, valid_from)
);

CREATE TABLE products (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE RESTRICT,
    category_id UUID,
    sku TEXT NOT NULL,
    barcode TEXT,
    name TEXT NOT NULL,
    description TEXT,
    unit_code TEXT NOT NULL DEFAULT 'unit',
    selling_price NUMERIC(18, 2) NOT NULL DEFAULT 0 CHECK (selling_price >= 0),
    cost_price NUMERIC(18, 4) CHECK (cost_price IS NULL OR cost_price >= 0),
    tax_rule_id UUID,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (id, organization_id),
    UNIQUE (organization_id, sku),
    FOREIGN KEY (category_id, organization_id)
        REFERENCES product_categories(id, organization_id) ON DELETE RESTRICT,
    FOREIGN KEY (tax_rule_id, organization_id)
        REFERENCES tax_rules(id, organization_id) ON DELETE RESTRICT
);
CREATE UNIQUE INDEX products_barcode_uidx
    ON products (organization_id, barcode) WHERE barcode IS NOT NULL;
CREATE INDEX products_search_idx
    ON products (organization_id, lower(name));

CREATE TABLE warehouses (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE RESTRICT,
    branch_id UUID NOT NULL,
    code TEXT NOT NULL,
    name TEXT NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (id, organization_id),
    UNIQUE (organization_id, code),
    FOREIGN KEY (branch_id, organization_id)
        REFERENCES branches(id, organization_id) ON DELETE RESTRICT
);

CREATE TABLE inventory_movements (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE RESTRICT,
    product_id UUID NOT NULL,
    warehouse_id UUID NOT NULL,
    movement_type TEXT NOT NULL CHECK (movement_type IN (
        'purchase_receipt', 'sale', 'customer_return', 'supplier_return',
        'transfer_in', 'transfer_out', 'damage', 'count_adjustment'
    )),
    quantity_delta NUMERIC(18, 3) NOT NULL CHECK (quantity_delta <> 0),
    unit_cost NUMERIC(18, 4) CHECK (unit_cost IS NULL OR unit_cost >= 0),
    source_type TEXT NOT NULL,
    source_id UUID NOT NULL,
    idempotency_key TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES users(id) ON DELETE RESTRICT,
    device_id TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    FOREIGN KEY (product_id, organization_id)
        REFERENCES products(id, organization_id) ON DELETE RESTRICT,
    FOREIGN KEY (warehouse_id, organization_id)
        REFERENCES warehouses(id, organization_id) ON DELETE RESTRICT,
    UNIQUE (organization_id, idempotency_key)
);
CREATE INDEX inventory_movements_balance_idx
    ON inventory_movements (organization_id, warehouse_id, product_id, occurred_at);

CREATE VIEW inventory_balances WITH (security_invoker = true) AS
SELECT organization_id, warehouse_id, product_id, SUM(quantity_delta) AS quantity_on_hand
FROM inventory_movements
GROUP BY organization_id, warehouse_id, product_id;

CREATE TABLE cash_registers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE RESTRICT,
    branch_id UUID NOT NULL,
    code TEXT NOT NULL,
    name TEXT NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (id, organization_id),
    UNIQUE (organization_id, code),
    FOREIGN KEY (branch_id, organization_id)
        REFERENCES branches(id, organization_id) ON DELETE RESTRICT
);

CREATE TABLE cash_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE RESTRICT,
    register_id UUID NOT NULL,
    opened_by UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    closed_by UUID REFERENCES users(id) ON DELETE RESTRICT,
    opening_amount NUMERIC(18, 2) NOT NULL CHECK (opening_amount >= 0),
    counted_closing_amount NUMERIC(18, 2) CHECK (counted_closing_amount IS NULL OR counted_closing_amount >= 0),
    expected_closing_amount NUMERIC(18, 2),
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'closed', 'reconciled')),
    opened_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    closed_at TIMESTAMPTZ,
    UNIQUE (id, organization_id),
    FOREIGN KEY (register_id, organization_id)
        REFERENCES cash_registers(id, organization_id) ON DELETE RESTRICT
);
CREATE UNIQUE INDEX cash_sessions_one_open_per_register
    ON cash_sessions (register_id) WHERE status = 'open';

CREATE TABLE cash_movements (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE RESTRICT,
    cash_session_id UUID NOT NULL,
    movement_type TEXT NOT NULL CHECK (movement_type IN ('cash_in', 'cash_out', 'float', 'cash_drop')),
    amount NUMERIC(18, 2) NOT NULL CHECK (amount > 0),
    reason TEXT NOT NULL,
    reference TEXT,
    created_by UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    FOREIGN KEY (cash_session_id, organization_id)
        REFERENCES cash_sessions(id, organization_id) ON DELETE RESTRICT
);

CREATE TABLE sales (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE RESTRICT,
    branch_id UUID NOT NULL,
    cash_session_id UUID,
    receipt_number TEXT,
    status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'completed', 'voided', 'returned')),
    currency_code CHAR(3) NOT NULL DEFAULT 'DZD' CHECK (currency_code = 'DZD'),
    subtotal NUMERIC(18, 2) NOT NULL DEFAULT 0 CHECK (subtotal >= 0),
    discount_total NUMERIC(18, 2) NOT NULL DEFAULT 0 CHECK (discount_total >= 0),
    tax_total NUMERIC(18, 2) NOT NULL DEFAULT 0 CHECK (tax_total >= 0),
    total_amount NUMERIC(18, 2) NOT NULL DEFAULT 0 CHECK (total_amount >= 0),
    idempotency_key TEXT NOT NULL,
    created_by UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    completed_at TIMESTAMPTZ,
    UNIQUE (id, organization_id),
    UNIQUE (organization_id, idempotency_key),
    UNIQUE (branch_id, receipt_number),
    FOREIGN KEY (branch_id, organization_id)
        REFERENCES branches(id, organization_id) ON DELETE RESTRICT,
    FOREIGN KEY (cash_session_id, organization_id)
        REFERENCES cash_sessions(id, organization_id) ON DELETE RESTRICT
);
CREATE INDEX sales_org_date_idx ON sales (organization_id, created_at DESC);

CREATE TABLE sale_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE RESTRICT,
    sale_id UUID NOT NULL,
    product_id UUID NOT NULL,
    sku_snapshot TEXT NOT NULL,
    name_snapshot TEXT NOT NULL,
    unit_code_snapshot TEXT NOT NULL,
    quantity NUMERIC(18, 3) NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(18, 2) NOT NULL CHECK (unit_price >= 0),
    discount_amount NUMERIC(18, 2) NOT NULL DEFAULT 0 CHECK (discount_amount >= 0),
    tax_amount NUMERIC(18, 2) NOT NULL DEFAULT 0 CHECK (tax_amount >= 0),
    line_total NUMERIC(18, 2) NOT NULL CHECK (line_total >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    FOREIGN KEY (sale_id, organization_id)
        REFERENCES sales(id, organization_id) ON DELETE RESTRICT,
    FOREIGN KEY (product_id, organization_id)
        REFERENCES products(id, organization_id) ON DELETE RESTRICT
);

CREATE TABLE payments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE RESTRICT,
    sale_id UUID NOT NULL,
    method TEXT NOT NULL CHECK (method IN ('cash', 'bank_transfer', 'tpe')),
    provider_name TEXT,
    terminal_reference TEXT,
    provider_transaction_reference TEXT,
    state TEXT NOT NULL CHECK (state IN ('created', 'pending', 'authorized', 'captured', 'declined', 'cancelled', 'refunded', 'unknown')),
    amount NUMERIC(18, 2) NOT NULL CHECK (amount > 0),
    currency_code CHAR(3) NOT NULL DEFAULT 'DZD' CHECK (currency_code = 'DZD'),
    idempotency_key TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    captured_at TIMESTAMPTZ,
    FOREIGN KEY (sale_id, organization_id)
        REFERENCES sales(id, organization_id) ON DELETE RESTRICT,
    UNIQUE (organization_id, idempotency_key)
);
CREATE INDEX payments_sale_idx ON payments (organization_id, sale_id);

CREATE TABLE suppliers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE RESTRICT,
    code TEXT NOT NULL,
    legal_name TEXT NOT NULL,
    phone TEXT,
    email TEXT,
    tax_identifier TEXT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (id, organization_id),
    UNIQUE (organization_id, code)
);

CREATE TABLE purchases (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE RESTRICT,
    branch_id UUID NOT NULL,
    supplier_id UUID NOT NULL,
    document_number TEXT,
    status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'ordered', 'part_received', 'received', 'cancelled')),
    currency_code CHAR(3) NOT NULL DEFAULT 'DZD' CHECK (currency_code = 'DZD'),
    subtotal NUMERIC(18, 2) NOT NULL DEFAULT 0 CHECK (subtotal >= 0),
    tax_total NUMERIC(18, 2) NOT NULL DEFAULT 0 CHECK (tax_total >= 0),
    total_amount NUMERIC(18, 2) NOT NULL DEFAULT 0 CHECK (total_amount >= 0),
    idempotency_key TEXT NOT NULL,
    created_by UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    received_at TIMESTAMPTZ,
    UNIQUE (id, organization_id),
    UNIQUE (organization_id, idempotency_key),
    FOREIGN KEY (branch_id, organization_id)
        REFERENCES branches(id, organization_id) ON DELETE RESTRICT,
    FOREIGN KEY (supplier_id, organization_id)
        REFERENCES suppliers(id, organization_id) ON DELETE RESTRICT
);

CREATE TABLE purchase_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE RESTRICT,
    purchase_id UUID NOT NULL,
    product_id UUID NOT NULL,
    quantity_ordered NUMERIC(18, 3) NOT NULL CHECK (quantity_ordered > 0),
    quantity_received NUMERIC(18, 3) NOT NULL DEFAULT 0 CHECK (quantity_received >= 0),
    unit_cost NUMERIC(18, 4) NOT NULL CHECK (unit_cost >= 0),
    tax_amount NUMERIC(18, 2) NOT NULL DEFAULT 0 CHECK (tax_amount >= 0),
    FOREIGN KEY (purchase_id, organization_id)
        REFERENCES purchases(id, organization_id) ON DELETE RESTRICT,
    FOREIGN KEY (product_id, organization_id)
        REFERENCES products(id, organization_id) ON DELETE RESTRICT
);

CREATE TABLE accounting_periods (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE RESTRICT,
    name TEXT NOT NULL,
    starts_on DATE NOT NULL,
    ends_on DATE NOT NULL,
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'closing', 'closed')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (ends_on >= starts_on),
    UNIQUE (id, organization_id),
    UNIQUE (organization_id, name)
);

CREATE TABLE chart_of_accounts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE RESTRICT,
    parent_id UUID,
    account_code TEXT NOT NULL,
    account_name TEXT NOT NULL,
    account_class TEXT NOT NULL CHECK (account_class IN ('asset', 'liability', 'equity', 'income', 'expense')),
    is_postable BOOLEAN NOT NULL DEFAULT TRUE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (id, organization_id),
    UNIQUE (organization_id, account_code),
    FOREIGN KEY (parent_id, organization_id)
        REFERENCES chart_of_accounts(id, organization_id) ON DELETE RESTRICT
);

CREATE TABLE journal_entries (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE RESTRICT,
    branch_id UUID,
    accounting_period_id UUID NOT NULL,
    entry_number TEXT NOT NULL,
    entry_date DATE NOT NULL,
    source_type TEXT NOT NULL,
    source_id UUID,
    description TEXT NOT NULL,
    currency_code CHAR(3) NOT NULL DEFAULT 'DZD' CHECK (currency_code = 'DZD'),
    status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'posted')),
    reverses_entry_id UUID,
    created_by UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    posted_by UUID REFERENCES users(id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    posted_at TIMESTAMPTZ,
    UNIQUE (id, organization_id),
    UNIQUE (organization_id, entry_number),
    FOREIGN KEY (branch_id, organization_id)
        REFERENCES branches(id, organization_id) ON DELETE RESTRICT,
    FOREIGN KEY (accounting_period_id, organization_id)
        REFERENCES accounting_periods(id, organization_id) ON DELETE RESTRICT,
    FOREIGN KEY (reverses_entry_id, organization_id)
        REFERENCES journal_entries(id, organization_id) ON DELETE RESTRICT
);
CREATE UNIQUE INDEX journal_entries_source_uidx
    ON journal_entries (organization_id, source_type, source_id)
    WHERE source_id IS NOT NULL;

CREATE TABLE journal_lines (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE RESTRICT,
    journal_entry_id UUID NOT NULL,
    account_id UUID NOT NULL,
    line_number INTEGER NOT NULL CHECK (line_number > 0),
    memo TEXT,
    debit NUMERIC(18, 2) NOT NULL DEFAULT 0 CHECK (debit >= 0),
    credit NUMERIC(18, 2) NOT NULL DEFAULT 0 CHECK (credit >= 0),
    CHECK ((debit > 0 AND credit = 0) OR (credit > 0 AND debit = 0)),
    FOREIGN KEY (journal_entry_id, organization_id)
        REFERENCES journal_entries(id, organization_id) ON DELETE RESTRICT,
    FOREIGN KEY (account_id, organization_id)
        REFERENCES chart_of_accounts(id, organization_id) ON DELETE RESTRICT,
    UNIQUE (journal_entry_id, line_number)
);
CREATE INDEX journal_lines_account_idx
    ON journal_lines (organization_id, account_id, journal_entry_id);

CREATE TABLE outbox_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE RESTRICT,
    aggregate_type TEXT NOT NULL,
    aggregate_id UUID NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    available_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ,
    attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    last_error_code TEXT
);
CREATE INDEX outbox_pending_idx
    ON outbox_events (available_at, occurred_at)
    WHERE published_at IS NULL;

CREATE TABLE inbox_events (
    event_id UUID PRIMARY KEY,
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE RESTRICT,
    source_node_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    processed_at TIMESTAMPTZ,
    processing_error_code TEXT
);

-- Immutable posted journal header.
CREATE FUNCTION protect_posted_journal_entry() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.status = 'posted' THEN
        RAISE EXCEPTION 'Posted journal entries are immutable'
            USING ERRCODE = '23514';
    END IF;
    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER journal_entry_immutable
BEFORE UPDATE OR DELETE ON journal_entries
FOR EACH ROW EXECUTE FUNCTION protect_posted_journal_entry();

-- Lines can be edited while the journal is draft, never after posting.
CREATE FUNCTION protect_posted_journal_lines() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    entry_status TEXT;
BEGIN
    IF TG_OP <> 'INSERT' THEN
        SELECT status INTO entry_status
        FROM journal_entries WHERE id = OLD.journal_entry_id;
        IF entry_status = 'posted' THEN
            RAISE EXCEPTION 'Lines of posted journal entries are immutable'
                USING ERRCODE = '23514';
        END IF;
    END IF;

    IF TG_OP <> 'DELETE' THEN
        SELECT status INTO entry_status
        FROM journal_entries WHERE id = NEW.journal_entry_id;
        IF entry_status = 'posted' THEN
            RAISE EXCEPTION 'Lines of posted journal entries are immutable'
                USING ERRCODE = '23514';
        END IF;
        RETURN NEW;
    END IF;
    RETURN OLD;
END;
$$;

CREATE TRIGGER journal_lines_immutable
BEFORE INSERT OR UPDATE OR DELETE ON journal_lines
FOR EACH ROW EXECUTE FUNCTION protect_posted_journal_lines();

-- Deferred validation sees all journal lines added in the posting transaction.
CREATE FUNCTION assert_journal_balanced() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    line_count BIGINT;
    debit_total NUMERIC(18, 2);
    credit_total NUMERIC(18, 2);
BEGIN
    IF NEW.status <> 'posted' THEN
        RETURN NEW;
    END IF;

    SELECT COUNT(*), COALESCE(SUM(debit), 0), COALESCE(SUM(credit), 0)
      INTO line_count, debit_total, credit_total
      FROM journal_lines
     WHERE journal_entry_id = NEW.id;

    IF line_count < 2 OR debit_total <> credit_total THEN
        RAISE EXCEPTION 'A posted journal must have at least two balanced lines'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END;
$$;

CREATE CONSTRAINT TRIGGER journal_entries_must_balance
AFTER INSERT OR UPDATE ON journal_entries
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION assert_journal_balanced();

-- Ledger rows are append-only; adjustments must use compensating movements.
CREATE FUNCTION reject_inventory_history_mutation() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Inventory movement history is append-only'
        USING ERRCODE = '23514';
END;
$$;

CREATE TRIGGER inventory_movements_append_only
BEFORE UPDATE OR DELETE ON inventory_movements
FOR EACH ROW EXECUTE FUNCTION reject_inventory_history_mutation();

-- Enable tenant RLS. The API sets app.organization_id transaction-locally
-- only after authenticating the user and verifying active membership.
ALTER TABLE organizations ENABLE ROW LEVEL SECURITY;
CREATE POLICY organization_scope ON organizations
    USING (id = NULLIF(current_setting('app.organization_id', true), '')::UUID)
    WITH CHECK (id = NULLIF(current_setting('app.organization_id', true), '')::UUID);

DO $$
DECLARE
    table_name TEXT;
BEGIN
    FOREACH table_name IN ARRAY ARRAY[
        'branches', 'memberships', 'product_categories', 'tax_rules', 'products',
        'warehouses', 'inventory_movements', 'cash_registers', 'cash_sessions',
        'cash_movements', 'sales', 'sale_items', 'payments', 'suppliers',
        'purchases', 'purchase_items', 'accounting_periods', 'chart_of_accounts',
        'journal_entries', 'journal_lines', 'outbox_events', 'inbox_events'
    ]
    LOOP
        EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', table_name);
        EXECUTE format(
            'CREATE POLICY tenant_scope ON %I USING (organization_id = NULLIF(current_setting(''app.organization_id'', true), '''')::UUID) WITH CHECK (organization_id = NULLIF(current_setting(''app.organization_id'', true), '''')::UUID)',
            table_name
        );
    END LOOP;
END;
$$;

-- The application role must not own these tables and must not have BYPASSRLS.


-- Device identity and append-only audit trail used by local/cloud operations.
CREATE TABLE device_nodes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE RESTRICT,
    branch_id UUID NOT NULL,
    device_key TEXT NOT NULL,
    display_name TEXT NOT NULL,
    credential_fingerprint TEXT,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'active', 'revoked')),
    last_seen_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (id, organization_id),
    UNIQUE (organization_id, device_key),
    FOREIGN KEY (branch_id, organization_id)
        REFERENCES branches(id, organization_id) ON DELETE RESTRICT
);

CREATE TABLE audit_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE RESTRICT,
    actor_user_id UUID REFERENCES users(id) ON DELETE RESTRICT,
    device_node_id UUID,
    action TEXT NOT NULL,
    subject_type TEXT NOT NULL,
    subject_id UUID,
    request_id TEXT,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    FOREIGN KEY (device_node_id, organization_id)
        REFERENCES device_nodes(id, organization_id) ON DELETE RESTRICT
);
CREATE INDEX audit_events_org_time_idx
    ON audit_events (organization_id, occurred_at DESC);
CREATE INDEX audit_events_subject_idx
    ON audit_events (organization_id, subject_type, subject_id, occurred_at DESC);

ALTER TABLE device_nodes ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON device_nodes
    USING (organization_id = NULLIF(current_setting('app.organization_id', true), '')::UUID)
    WITH CHECK (organization_id = NULLIF(current_setting('app.organization_id', true), '')::UUID);

ALTER TABLE audit_events ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON audit_events
    USING (organization_id = NULLIF(current_setting('app.organization_id', true), '')::UUID)
    WITH CHECK (organization_id = NULLIF(current_setting('app.organization_id', true), '')::UUID);

CREATE FUNCTION reject_audit_history_mutation() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Audit history is append-only'
        USING ERRCODE = '23514';
END;
$$;

CREATE TRIGGER audit_events_append_only
BEFORE UPDATE OR DELETE ON audit_events
FOR EACH ROW EXECUTE FUNCTION reject_audit_history_mutation();
