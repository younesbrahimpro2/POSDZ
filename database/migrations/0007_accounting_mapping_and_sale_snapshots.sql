-- POSDZ accounting posting map and sale journal snapshots, migration 0007.

ALTER TABLE branches
    ADD COLUMN next_receipt_number BIGINT NOT NULL DEFAULT 1
        CHECK (next_receipt_number > 0),
    ADD COLUMN next_journal_entry_number BIGINT NOT NULL DEFAULT 1
        CHECK (next_journal_entry_number > 0);

ALTER TABLE sale_items
    ADD COLUMN warehouse_id UUID,
    ADD COLUMN tax_rate_snapshot NUMERIC(9, 6) NOT NULL DEFAULT 0
        CHECK (tax_rate_snapshot >= 0 AND tax_rate_snapshot <= 1),
    ADD COLUMN unit_cost_snapshot NUMERIC(18, 4) NOT NULL DEFAULT 0
        CHECK (unit_cost_snapshot >= 0);

ALTER TABLE sale_items
    ADD CONSTRAINT sale_items_warehouse_org_fk
    FOREIGN KEY (warehouse_id, organization_id)
    REFERENCES warehouses(id, organization_id) ON DELETE RESTRICT;

CREATE TABLE organization_accounting_mappings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE RESTRICT,
    cash_account_id UUID NOT NULL,
    bank_transfer_account_id UUID NOT NULL,
    tpe_clearing_account_id UUID NOT NULL,
    sales_revenue_account_id UUID NOT NULL,
    output_tax_account_id UUID,
    inventory_account_id UUID NOT NULL,
    cost_of_goods_sold_account_id UUID NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (organization_id),
    UNIQUE (id, organization_id),
    FOREIGN KEY (cash_account_id, organization_id)
        REFERENCES chart_of_accounts(id, organization_id) ON DELETE RESTRICT,
    FOREIGN KEY (bank_transfer_account_id, organization_id)
        REFERENCES chart_of_accounts(id, organization_id) ON DELETE RESTRICT,
    FOREIGN KEY (tpe_clearing_account_id, organization_id)
        REFERENCES chart_of_accounts(id, organization_id) ON DELETE RESTRICT,
    FOREIGN KEY (sales_revenue_account_id, organization_id)
        REFERENCES chart_of_accounts(id, organization_id) ON DELETE RESTRICT,
    FOREIGN KEY (output_tax_account_id, organization_id)
        REFERENCES chart_of_accounts(id, organization_id) ON DELETE RESTRICT,
    FOREIGN KEY (inventory_account_id, organization_id)
        REFERENCES chart_of_accounts(id, organization_id) ON DELETE RESTRICT,
    FOREIGN KEY (cost_of_goods_sold_account_id, organization_id)
        REFERENCES chart_of_accounts(id, organization_id) ON DELETE RESTRICT
);

ALTER TABLE organization_accounting_mappings ENABLE ROW LEVEL SECURITY;
ALTER TABLE organization_accounting_mappings FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON organization_accounting_mappings
    USING (organization_id = NULLIF(current_setting('app.organization_id', true), '')::UUID)
    WITH CHECK (organization_id = NULLIF(current_setting('app.organization_id', true), '')::UUID);

GRANT SELECT, INSERT, UPDATE ON organization_accounting_mappings TO posdz_app;
