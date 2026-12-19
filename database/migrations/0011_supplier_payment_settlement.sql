-- POSDZ supplier payment allocation and settlement ledger, migration 0011.

ALTER TABLE purchases
    ADD CONSTRAINT purchases_id_supplier_org_unique
        UNIQUE (id, supplier_id, organization_id);

ALTER TABLE purchase_receipts
    ADD COLUMN supplier_id UUID;

UPDATE purchase_receipts AS receipt
   SET supplier_id = purchase.supplier_id
  FROM purchases AS purchase
 WHERE purchase.id = receipt.purchase_id
   AND purchase.organization_id = receipt.organization_id;

ALTER TABLE purchase_receipts
    ALTER COLUMN supplier_id SET NOT NULL,
    ADD CONSTRAINT purchase_receipts_id_supplier_org_unique
        UNIQUE (id, supplier_id, organization_id),
    ADD CONSTRAINT purchase_receipts_purchase_supplier_fk
        FOREIGN KEY (purchase_id, supplier_id, organization_id)
        REFERENCES purchases(id, supplier_id, organization_id) ON DELETE RESTRICT;

ALTER TABLE cash_movements
    ADD CONSTRAINT cash_movements_id_org_unique
        UNIQUE (id, organization_id);

CREATE TABLE supplier_payments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE RESTRICT,
    supplier_id UUID NOT NULL,
    branch_id UUID NOT NULL,
    payment_method TEXT NOT NULL CHECK (payment_method IN ('cash', 'bank_transfer')),
    cash_session_id UUID,
    cash_movement_id UUID,
    reference TEXT,
    amount NUMERIC(18, 2) NOT NULL CHECK (amount > 0),
    currency_code CHAR(3) NOT NULL DEFAULT 'DZD' CHECK (currency_code = 'DZD'),
    idempotency_key TEXT NOT NULL,
    request_fingerprint CHAR(64) NOT NULL,
    journal_entry_id UUID NOT NULL,
    paid_by UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    paid_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (id, organization_id),
    UNIQUE (id, supplier_id, organization_id),
    UNIQUE (organization_id, idempotency_key),
    UNIQUE (cash_movement_id),
    FOREIGN KEY (supplier_id, organization_id)
        REFERENCES suppliers(id, organization_id) ON DELETE RESTRICT,
    FOREIGN KEY (branch_id, organization_id)
        REFERENCES branches(id, organization_id) ON DELETE RESTRICT,
    FOREIGN KEY (cash_session_id, organization_id)
        REFERENCES cash_sessions(id, organization_id) ON DELETE RESTRICT,
    FOREIGN KEY (cash_movement_id, organization_id)
        REFERENCES cash_movements(id, organization_id) ON DELETE RESTRICT,
    FOREIGN KEY (journal_entry_id, branch_id, organization_id)
        REFERENCES journal_entries(id, branch_id, organization_id) ON DELETE RESTRICT,
    CONSTRAINT supplier_payments_method_session_check
        CHECK (
            (payment_method = 'cash' AND cash_session_id IS NOT NULL
                AND cash_movement_id IS NOT NULL)
            OR
            (payment_method = 'bank_transfer' AND cash_session_id IS NULL
                AND cash_movement_id IS NULL)
        )
);

CREATE TABLE supplier_payment_allocations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE RESTRICT,
    payment_id UUID NOT NULL,
    supplier_id UUID NOT NULL,
    receipt_id UUID NOT NULL,
    amount NUMERIC(18, 2) NOT NULL CHECK (amount > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (id, organization_id),
    UNIQUE (payment_id, receipt_id),
    FOREIGN KEY (payment_id, supplier_id, organization_id)
        REFERENCES supplier_payments(id, supplier_id, organization_id) ON DELETE RESTRICT,
    FOREIGN KEY (receipt_id, supplier_id, organization_id)
        REFERENCES purchase_receipts(id, supplier_id, organization_id) ON DELETE RESTRICT
);

CREATE INDEX supplier_payments_supplier_date_idx
    ON supplier_payments (organization_id, supplier_id, paid_at DESC);
CREATE INDEX supplier_payment_allocations_receipt_idx
    ON supplier_payment_allocations (organization_id, receipt_id);

ALTER TABLE supplier_payments ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON supplier_payments
    USING (organization_id = NULLIF(current_setting('app.organization_id', true), '')::UUID)
    WITH CHECK (organization_id = NULLIF(current_setting('app.organization_id', true), '')::UUID);

ALTER TABLE supplier_payment_allocations ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON supplier_payment_allocations
    USING (organization_id = NULLIF(current_setting('app.organization_id', true), '')::UUID)
    WITH CHECK (organization_id = NULLIF(current_setting('app.organization_id', true), '')::UUID);

GRANT SELECT, INSERT ON supplier_payments, supplier_payment_allocations TO posdz_app;

CREATE FUNCTION reject_supplier_payment_mutation() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Supplier payment history is immutable'
        USING ERRCODE = '23514';
END;
$$;

CREATE TRIGGER supplier_payments_immutable
BEFORE UPDATE OR DELETE ON supplier_payments
FOR EACH ROW EXECUTE FUNCTION reject_supplier_payment_mutation();

CREATE TRIGGER supplier_payment_allocations_immutable
BEFORE UPDATE OR DELETE ON supplier_payment_allocations
FOR EACH ROW EXECUTE FUNCTION reject_supplier_payment_mutation();
