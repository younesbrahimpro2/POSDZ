-- POSDZ supplier returns and payable credits, migration 0013.

ALTER TABLE branches
    ADD COLUMN next_supplier_return_number BIGINT NOT NULL DEFAULT 1
        CHECK (next_supplier_return_number > 0);

ALTER TABLE purchase_receipt_items
    ADD CONSTRAINT purchase_receipt_items_id_receipt_product_org_unique
        UNIQUE (id, receipt_id, product_id, organization_id);

CREATE TABLE supplier_returns (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE RESTRICT,
    supplier_id UUID NOT NULL,
    purchase_id UUID NOT NULL,
    receipt_id UUID NOT NULL,
    branch_id UUID NOT NULL,
    warehouse_id UUID NOT NULL,
    return_reference TEXT NOT NULL,
    supplier_credit_note TEXT,
    reason TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_fingerprint CHAR(64) NOT NULL,
    subtotal NUMERIC(18, 2) NOT NULL CHECK (subtotal > 0),
    tax_total NUMERIC(18, 2) NOT NULL DEFAULT 0 CHECK (tax_total >= 0),
    total_amount NUMERIC(18, 2) NOT NULL CHECK (total_amount > 0),
    journal_entry_id UUID NOT NULL,
    returned_by UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    returned_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (id, organization_id),
    UNIQUE (id, supplier_id, organization_id),
    UNIQUE (id, receipt_id, organization_id),
    UNIQUE (organization_id, return_reference),
    UNIQUE (organization_id, idempotency_key),
    FOREIGN KEY (supplier_id, organization_id)
        REFERENCES suppliers(id, organization_id) ON DELETE RESTRICT,
    FOREIGN KEY (purchase_id, supplier_id, organization_id)
        REFERENCES purchases(id, supplier_id, organization_id) ON DELETE RESTRICT,
    FOREIGN KEY (receipt_id, supplier_id, organization_id)
        REFERENCES purchase_receipts(id, supplier_id, organization_id) ON DELETE RESTRICT,
    FOREIGN KEY (receipt_id, purchase_id, organization_id)
        REFERENCES purchase_receipts(id, purchase_id, organization_id) ON DELETE RESTRICT,
    FOREIGN KEY (branch_id, organization_id)
        REFERENCES branches(id, organization_id) ON DELETE RESTRICT,
    FOREIGN KEY (warehouse_id, branch_id, organization_id)
        REFERENCES warehouses(id, branch_id, organization_id) ON DELETE RESTRICT,
    FOREIGN KEY (journal_entry_id, branch_id, organization_id)
        REFERENCES journal_entries(id, branch_id, organization_id) ON DELETE RESTRICT
);

CREATE TABLE supplier_return_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE RESTRICT,
    supplier_return_id UUID NOT NULL,
    receipt_id UUID NOT NULL,
    receipt_item_id UUID NOT NULL,
    product_id UUID NOT NULL,
    quantity_returned NUMERIC(18, 3) NOT NULL CHECK (quantity_returned > 0),
    unit_cost NUMERIC(18, 4) NOT NULL CHECK (unit_cost > 0),
    subtotal NUMERIC(18, 2) NOT NULL CHECK (subtotal > 0),
    tax_amount NUMERIC(18, 2) NOT NULL DEFAULT 0 CHECK (tax_amount >= 0),
    total_amount NUMERIC(18, 2) NOT NULL CHECK (total_amount > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (supplier_return_id, receipt_item_id),
    FOREIGN KEY (supplier_return_id, receipt_id, organization_id)
        REFERENCES supplier_returns(id, receipt_id, organization_id) ON DELETE RESTRICT,
    FOREIGN KEY (receipt_item_id, receipt_id, product_id, organization_id)
        REFERENCES purchase_receipt_items(id, receipt_id, product_id, organization_id)
        ON DELETE RESTRICT,
    FOREIGN KEY (product_id, organization_id)
        REFERENCES products(id, organization_id) ON DELETE RESTRICT
);

CREATE INDEX supplier_returns_supplier_date_idx
    ON supplier_returns (organization_id, supplier_id, returned_at DESC);
CREATE INDEX supplier_return_items_receipt_item_idx
    ON supplier_return_items (organization_id, receipt_item_id);

ALTER TABLE supplier_returns ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON supplier_returns
    USING (organization_id = NULLIF(current_setting('app.organization_id', true), '')::UUID)
    WITH CHECK (organization_id = NULLIF(current_setting('app.organization_id', true), '')::UUID);

ALTER TABLE supplier_return_items ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON supplier_return_items
    USING (organization_id = NULLIF(current_setting('app.organization_id', true), '')::UUID)
    WITH CHECK (organization_id = NULLIF(current_setting('app.organization_id', true), '')::UUID);

GRANT SELECT, INSERT ON supplier_returns, supplier_return_items TO posdz_app;

CREATE FUNCTION reject_supplier_return_mutation() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Supplier return history is immutable'
        USING ERRCODE = '23514';
END;
$$;

CREATE TRIGGER supplier_returns_immutable
BEFORE UPDATE OR DELETE ON supplier_returns
FOR EACH ROW EXECUTE FUNCTION reject_supplier_return_mutation();

CREATE TRIGGER supplier_return_items_immutable
BEFORE UPDATE OR DELETE ON supplier_return_items
FOR EACH ROW EXECUTE FUNCTION reject_supplier_return_mutation();
