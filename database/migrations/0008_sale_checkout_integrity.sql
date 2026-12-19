-- POSDZ immutable completed sale history and manual payment confirmation, migration 0008.

ALTER TABLE sales
    ADD COLUMN request_fingerprint CHAR(64);

ALTER TABLE payments
    ADD COLUMN confirmation_mode TEXT NOT NULL DEFAULT 'manual'
        CHECK (confirmation_mode IN ('manual', 'provider')),
    ADD COLUMN confirmed_by UUID REFERENCES users(id) ON DELETE RESTRICT;

CREATE FUNCTION protect_completed_sale_header() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.status = 'completed' THEN
        RAISE EXCEPTION 'Completed sales are immutable; use a return or reversal document'
            USING ERRCODE = '23514';
    END IF;
    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER completed_sales_immutable
BEFORE UPDATE OR DELETE ON sales
FOR EACH ROW EXECUTE FUNCTION protect_completed_sale_header();

CREATE FUNCTION protect_completed_sale_items() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    parent_sale_id UUID;
    parent_status TEXT;
BEGIN
    parent_sale_id := CASE WHEN TG_OP = 'DELETE' THEN OLD.sale_id ELSE NEW.sale_id END;

    SELECT status INTO parent_status
      FROM sales
     WHERE id = parent_sale_id;

    IF parent_status = 'completed' THEN
        RAISE EXCEPTION 'Items belonging to completed sales are immutable'
            USING ERRCODE = '23514';
    END IF;

    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER completed_sale_items_immutable
BEFORE INSERT OR UPDATE OR DELETE ON sale_items
FOR EACH ROW EXECUTE FUNCTION protect_completed_sale_items();

CREATE FUNCTION protect_completed_sale_payments() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    parent_sale_id UUID;
    parent_status TEXT;
BEGIN
    parent_sale_id := CASE WHEN TG_OP = 'DELETE' THEN OLD.sale_id ELSE NEW.sale_id END;

    SELECT status INTO parent_status
      FROM sales
     WHERE id = parent_sale_id;

    IF parent_status = 'completed' THEN
        RAISE EXCEPTION 'Payments belonging to completed sales are immutable'
            USING ERRCODE = '23514';
    END IF;

    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER completed_sale_payments_immutable
BEFORE INSERT OR UPDATE OR DELETE ON payments
FOR EACH ROW EXECUTE FUNCTION protect_completed_sale_payments();

CREATE INDEX sales_branch_completed_date_idx
    ON sales (organization_id, branch_id, completed_at DESC)
    WHERE status = 'completed';

GRANT SELECT, INSERT, UPDATE ON sales, sale_items, payments TO posdz_app;
