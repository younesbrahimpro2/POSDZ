-- POSDZ cross-warehouse stock transfers, migration 0012.

CREATE TABLE stock_transfers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE RESTRICT,
    transfer_reference TEXT NOT NULL,
    source_branch_id UUID NOT NULL,
    destination_branch_id UUID NOT NULL,
    source_warehouse_id UUID NOT NULL,
    destination_warehouse_id UUID NOT NULL,
    status TEXT NOT NULL DEFAULT 'completed' CHECK (status = 'completed'),
    note TEXT,
    idempotency_key TEXT NOT NULL,
    request_fingerprint CHAR(64) NOT NULL,
    created_by UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    completed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (id, organization_id),
    UNIQUE (organization_id, transfer_reference),
    UNIQUE (organization_id, idempotency_key),
    FOREIGN KEY (source_branch_id, organization_id)
        REFERENCES branches(id, organization_id) ON DELETE RESTRICT,
    FOREIGN KEY (destination_branch_id, organization_id)
        REFERENCES branches(id, organization_id) ON DELETE RESTRICT,
    FOREIGN KEY (source_warehouse_id, source_branch_id, organization_id)
        REFERENCES warehouses(id, branch_id, organization_id) ON DELETE RESTRICT,
    FOREIGN KEY (destination_warehouse_id, destination_branch_id, organization_id)
        REFERENCES warehouses(id, branch_id, organization_id) ON DELETE RESTRICT,
    CHECK (source_warehouse_id <> destination_warehouse_id)
);

CREATE TABLE stock_transfer_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE RESTRICT,
    transfer_id UUID NOT NULL,
    product_id UUID NOT NULL,
    quantity NUMERIC(18, 3) NOT NULL CHECK (quantity > 0),
    unit_cost NUMERIC(18, 4) NOT NULL CHECK (unit_cost >= 0),
    source_balance_after NUMERIC(18, 3) NOT NULL CHECK (source_balance_after >= 0),
    destination_balance_after NUMERIC(18, 3) NOT NULL CHECK (destination_balance_after >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (transfer_id, product_id),
    UNIQUE (id, organization_id),
    FOREIGN KEY (transfer_id, organization_id)
        REFERENCES stock_transfers(id, organization_id) ON DELETE RESTRICT,
    FOREIGN KEY (product_id, organization_id)
        REFERENCES products(id, organization_id) ON DELETE RESTRICT
);

CREATE INDEX stock_transfers_source_date_idx
    ON stock_transfers (organization_id, source_branch_id, completed_at DESC);
CREATE INDEX stock_transfers_destination_date_idx
    ON stock_transfers (organization_id, destination_branch_id, completed_at DESC);
CREATE INDEX stock_transfer_items_product_idx
    ON stock_transfer_items (organization_id, product_id, created_at DESC);

ALTER TABLE stock_transfers ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON stock_transfers
    USING (organization_id = NULLIF(current_setting('app.organization_id', true), '')::UUID)
    WITH CHECK (organization_id = NULLIF(current_setting('app.organization_id', true), '')::UUID);

ALTER TABLE stock_transfer_items ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON stock_transfer_items
    USING (organization_id = NULLIF(current_setting('app.organization_id', true), '')::UUID)
    WITH CHECK (organization_id = NULLIF(current_setting('app.organization_id', true), '')::UUID);

GRANT SELECT, INSERT ON stock_transfers, stock_transfer_items TO posdz_app;

CREATE FUNCTION reject_stock_transfer_mutation() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Completed stock transfer history is immutable'
        USING ERRCODE = '23514';
END;
$$;

CREATE TRIGGER stock_transfers_immutable
BEFORE UPDATE OR DELETE ON stock_transfers
FOR EACH ROW EXECUTE FUNCTION reject_stock_transfer_mutation();

CREATE TRIGGER stock_transfer_items_immutable
BEFORE UPDATE OR DELETE ON stock_transfer_items
FOR EACH ROW EXECUTE FUNCTION reject_stock_transfer_mutation();
