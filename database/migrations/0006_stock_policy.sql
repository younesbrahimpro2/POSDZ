-- POSDZ stock policy, migration 0006.
ALTER TABLE organizations
    ADD COLUMN allow_negative_stock BOOLEAN NOT NULL DEFAULT FALSE;
