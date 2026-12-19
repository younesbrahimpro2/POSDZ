-- POSDZ stock policy, migration 0006.
ALTER TABLE organizations
    ADD COLUMN allow_negative_stock BOOLEAN NOT NULL DEFAULT FALSE;

ALTER TABLE inventory_movements
    ADD COLUMN reason TEXT,
    ADD COLUMN balance_after NUMERIC(18, 3);
