-- POSDZ purchase receipt cross-record integrity, migration 0010.

-- Composite unique keys let PostgreSQL enforce that a receipt's branch,
-- warehouse, purchase and journal all belong to the same operational context.
ALTER TABLE purchases
    ADD CONSTRAINT purchases_id_branch_org_unique
        UNIQUE (id, branch_id, organization_id);

ALTER TABLE warehouses
    ADD CONSTRAINT warehouses_id_branch_org_unique
        UNIQUE (id, branch_id, organization_id);

ALTER TABLE purchase_items
    ADD CONSTRAINT purchase_items_id_purchase_product_org_unique
        UNIQUE (id, purchase_id, product_id, organization_id);

ALTER TABLE journal_entries
    ADD CONSTRAINT journal_entries_id_branch_org_unique
        UNIQUE (id, branch_id, organization_id);

ALTER TABLE purchase_receipts
    ADD CONSTRAINT purchase_receipts_id_purchase_org_unique
        UNIQUE (id, purchase_id, organization_id),
    ADD CONSTRAINT purchase_receipts_id_branch_org_unique
        UNIQUE (id, branch_id, organization_id),
    ADD CONSTRAINT purchase_receipts_purchase_branch_fk
        FOREIGN KEY (purchase_id, branch_id, organization_id)
        REFERENCES purchases(id, branch_id, organization_id) ON DELETE RESTRICT,
    ADD CONSTRAINT purchase_receipts_warehouse_branch_fk
        FOREIGN KEY (warehouse_id, branch_id, organization_id)
        REFERENCES warehouses(id, branch_id, organization_id) ON DELETE RESTRICT,
    ADD CONSTRAINT purchase_receipts_journal_branch_fk
        FOREIGN KEY (journal_entry_id, branch_id, organization_id)
        REFERENCES journal_entries(id, branch_id, organization_id) ON DELETE RESTRICT;

ALTER TABLE purchase_receipt_items
    ADD CONSTRAINT purchase_receipt_items_receipt_purchase_fk
        FOREIGN KEY (receipt_id, purchase_id, organization_id)
        REFERENCES purchase_receipts(id, purchase_id, organization_id) ON DELETE RESTRICT,
    ADD CONSTRAINT purchase_receipt_items_purchase_product_fk
        FOREIGN KEY (purchase_item_id, purchase_id, product_id, organization_id)
        REFERENCES purchase_items(id, purchase_id, product_id, organization_id) ON DELETE RESTRICT;
