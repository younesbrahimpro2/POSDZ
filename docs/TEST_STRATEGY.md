# Verification strategy

## Frontend
Typecheck/lint/build; Playwright at 320px/tablet/desktop; Arabic RTL and French/English LTR; long strings and numeric formats; keyboard/focus/screen-reader/reduced motion; loading/empty/error/retry/offline/success.

## API and data
Unit tests for domain rules; disposable PostgreSQL integration tests; authZ and cross-tenant tests under non-owner role; response contract tests; migration fresh-install and upgrade tests.

## Financial invariants
Decimal/rounding, duplicate idempotency, concurrent stock/sales, rollback on failed payment/ledger, journal balance and immutability, traceable returns/reversals.

## Sync and operations
At-least-once delivery with idempotent processing; duplicate/delayed/out-of-order events; worker restart; commit-before-ack network failure; backup integrity and restore; realistic load and EXPLAIN (ANALYZE, BUFFERS).

Only commands actually executed can be PASS. Report FAIL, NOT RUN or BLOCKED honestly.
