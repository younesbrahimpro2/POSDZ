-- POSDZ supplier purchasing, partial receipts and payable posting, migration 0009.

ALTER TABLE branches
    ADD COLUMN next_purchase_receipt_number BIGINT NOT NULL DEFAULT 1
        CHECK (next_purchase_receipt_number > 0);

ALTER TABLE purchases
    ADD COLUMN request_fingerprint CHAR(64);

ALTER TABLE purchase_items
    ADD CONSTRAINT purchase_items_quantity_received_limit
        CHECK (quantity_received <= quantity_ordered),
    ADD CONSTRAINT purchase_items_id_purchase_org_unique
        UNIQUE (id, purchase_id, organization_id);

ALTER TABLE organization_accounting_mappings
    ADD COLUMN accounts_payable_account_id UUID,
    ADD COLUMN input_tax_account_id UUID,
    ADD CONSTRAINT accounting_mapping_payables_account_fk
        FOREIGN KEY (accounts_payable_account_id, organization_id)
        REFERENCES chart_of_accounts(id, organization_id) ON DELETE RESTRICT,
    ADD CONSTRAINT accounting_mapping_input_tax_account_fk
        FOREIGN KEY (input_tax_account_id, organization_id)
        REFERENCES chart_of_accounts(id, organization_id) ON DELETE RESTRICT;

CREATE TABLE purchase_receipts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE RESTRICT,
    purchase_id UUID NOT NULL,
    branch_id UUID NOT NULL,
    warehouse_id UUID NOT NULL,
    receipt_number TEXT NOT NULL,
    supplier_delivery_note TEXT,
    idempotency_key TEXT NOT NULL,
    request_fingerprint CHAR(64) NOT NULL,
    subtotal NUMERIC(18, 2) NOT NULL CHECK (subtotal > 0),
    tax_total NUMERIC(18, 2) NOT NULL DEFAULT 0 CHECK (tax_total >= 0),
    total_amount NUMERIC(18, 2) NOT NULL CHECK (total_amount > 0),
    journal_entry_id UUID NOT NULL,
    received_by UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (id, organization_id),
    UNIQUE (organization_id, idempotency_key),
    UNIQUE (organization_id, receipt_number),
    FOREIGN KEY (purchase_id, organization_id)
        REFERENCES purchases(id, organization_id) ON DELETE RESTRICT,
    FOREIGN KEY (branch_id, organization_id)
        REFERENCES branches(id, organization_id) ON DELETE RESTRICT,
    FOREIGN KEY (warehouse_id, organization_id)
        REFERENCES warehouses(id, organization_id) ON DELETE RESTRICT,
    FOREIGN KEY (journal_entry_id, organization_id)
        REFERENCES journal_entries(id, organization_id) ON DELETE RESTRICT
);

CREATE TABLE purchase_receipt_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE RESTRICT,
    receipt_id UUID NOT NULL,
    purchase_id UUID NOT NULL,
    purchase_item_id UUID NOT NULL,
    product_id UUID NOT NULL,
    quantity_received NUMERIC(18, 3) NOT NULL CHECK (quantity_received > 0),
    unit_cost NUMERIC(18, 4) NOT NULL CHECK (unit_cost > 0),
    subtotal NUMERIC(18, 2) NOT NULL CHECK (subtotal > 0),
    tax_amount NUMERIC(18, 2) NOT NULL DEFAULT 0 CHECK (tax_amount >= 0),
    total_amount NUMERIC(18, 2) NOT NULL CHECK (total_amount > 0),
    UNIQUE (receipt_id, purchase_item_id),
    FOREIGN KEY (receipt_id, organization_id)
        REFERENCES purchase_receipts(id, organization_id) ON DELETE RESTRICT,
    FOREIGN KEY (purchase_item_id, purchase_id, organization_id)
        REFERENCES purchase_items(id, purchase_id, organization_id) ON DELETE RESTRICT,
    FOREIGN KEY (product_id, organization_id)
        REFERENCES products(id, organization_id) ON DELETE RESTRICT
);

CREATE INDEX purchase_receipts_purchase_idx
    ON purchase_receipts (organization_id, purchase_id, created_at DESC);
CREATE INDEX purchase_receipt_items_purchase_item_idx
    ON purchase_receipt_items (organization_id, purchase_item_id);

ALTER TABLE purchase_receipts ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON purchase_receipts
    USING (organization_id = NULLIF(current_setting('app.organization_id', true), '')::UUID)
    WITH CHECK (organization_id = NULLIF(current_setting('app.organization_id', true), '')::UUID);

ALTER TABLE purchase_receipt_items ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON purchase_receipt_items
    USING (organization_id = NULLIF(current_setting('app.organization_id', true), '')::UUID)
    WITH CHECK (organization_id = NULLIF(current_setting('app.organization_id', true), '')::UUID);

GRANT SELECT, INSERT ON purchase_receipts, purchase_receipt_items TO posdz_app;

CREATE FUNCTION reject_purchase_receipt_history_mutation() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Purchase receipt history is immutable'
        USING ERRCODE = '23514';
END;
$$;

CREATE TRIGGER purchase_receipts_immutable
BEFORE UPDATE OR DELETE ON purchase_receipts
FOR EACH ROW EXECUTE FUNCTION reject_purchase_receipt_history_mutation();

CREATE TRIGGER purchase_receipt_items_immutable
BEFORE UPDATE OR DELETE ON purchase_receipt_items
FOR EACH ROW EXECUTE FUNCTION reject_purchase_receipt_history_mutation();
