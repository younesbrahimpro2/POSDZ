-- POSDZ auditable product price history, migration 0004.
CREATE TABLE product_price_history (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE RESTRICT,
    product_id UUID NOT NULL,
    old_price NUMERIC(18, 2) NOT NULL CHECK (old_price >= 0),
    new_price NUMERIC(18, 2) NOT NULL CHECK (new_price >= 0),
    changed_by UUID REFERENCES users(id) ON DELETE RESTRICT,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    change_reason TEXT,
    FOREIGN KEY (product_id, organization_id)
        REFERENCES products(id, organization_id) ON DELETE RESTRICT,
    CHECK (old_price <> new_price)
);

CREATE INDEX product_price_history_product_time_idx
    ON product_price_history (organization_id, product_id, changed_at DESC);

ALTER TABLE product_price_history ENABLE ROW LEVEL SECURITY;
ALTER TABLE product_price_history FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON product_price_history
    USING (organization_id = NULLIF(current_setting('app.organization_id', true), '')::UUID)
    WITH CHECK (organization_id = NULLIF(current_setting('app.organization_id', true), '')::UUID);

CREATE FUNCTION record_product_price_change() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.selling_price IS DISTINCT FROM NEW.selling_price THEN
        INSERT INTO product_price_history (
            organization_id, product_id, old_price, new_price, changed_by, change_reason
        )
        VALUES (
            OLD.organization_id,
            OLD.id,
            OLD.selling_price,
            NEW.selling_price,
            NULLIF(current_setting('app.user_id', true), '')::UUID,
            'price_updated'
        );
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER products_price_history
AFTER UPDATE OF selling_price ON products
FOR EACH ROW EXECUTE FUNCTION record_product_price_change();

CREATE FUNCTION reject_product_price_history_mutation() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Product price history is append-only'
        USING ERRCODE = '23514';
END;
$$;

CREATE TRIGGER product_price_history_append_only
BEFORE UPDATE OR DELETE ON product_price_history
FOR EACH ROW EXECUTE FUNCTION reject_product_price_history_mutation();

GRANT SELECT, INSERT ON product_price_history TO posdz_app;
