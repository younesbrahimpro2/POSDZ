-- POSDZ cash-session idempotency and immutable cash movement history, migration 0005.

ALTER TABLE cash_sessions
    ADD COLUMN idempotency_key TEXT;

CREATE UNIQUE INDEX cash_sessions_idempotency_uidx
    ON cash_sessions (organization_id, idempotency_key)
    WHERE idempotency_key IS NOT NULL;

ALTER TABLE cash_movements
    ADD COLUMN idempotency_key TEXT;

CREATE UNIQUE INDEX cash_movements_idempotency_uidx
    ON cash_movements (organization_id, idempotency_key)
    WHERE idempotency_key IS NOT NULL;

CREATE INDEX cash_movements_session_time_idx
    ON cash_movements (organization_id, cash_session_id, created_at);

ALTER TABLE cash_sessions
    ADD CONSTRAINT cash_session_close_state_check
    CHECK (
        (status = 'open'
            AND closed_at IS NULL
            AND counted_closing_amount IS NULL
            AND expected_closing_amount IS NULL)
        OR
        (status IN ('closed', 'reconciled')
            AND closed_at IS NOT NULL
            AND counted_closing_amount IS NOT NULL
            AND expected_closing_amount IS NOT NULL)
    );

CREATE FUNCTION reject_cash_movement_mutation() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Cash movement history is append-only'
        USING ERRCODE = '23514';
END;
$$;

CREATE TRIGGER cash_movements_append_only
BEFORE UPDATE OR DELETE ON cash_movements
FOR EACH ROW EXECUTE FUNCTION reject_cash_movement_mutation();

REVOKE UPDATE, DELETE ON cash_movements FROM posdz_app;
GRANT SELECT, INSERT ON cash_movements TO posdz_app;
