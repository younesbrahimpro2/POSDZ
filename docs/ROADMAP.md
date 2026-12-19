# Delivery roadmap

## Phase 0 — foundation
Repo standards, monorepo, responsive shell, API health, DB connection boundary, core PostgreSQL model and engineering docs.

## Phase 1 — identity and organisation
Secure sessions, organisation setup, memberships/RBAC, branches and devices, tenant-aware API and RLS tests. First usable catalogue CRUD and cashier register/session opening, cash movements, closing and reconciliation.

## Phase 2 — catalogue and POS vertical slice
Products/categories/barcodes/price snapshots, cash session, sale draft, tax/discount calculation, payment record, receipt, atomic stock/accounting/outbox writes, browser E2E and idempotency/concurrency tests.

## Phase 3 — stock and purchasing
**Implemented:** Warehouses, immutable stock ledger movements, opening stock/count adjustments, atomic cross-warehouse transfers with weighted-average cost preservation, supplier directory, idempotent purchase orders, order confirmation, partial/full receipts, immutable receipt snapshots, supplier returns with payable credits, payable/input-tax account mapping, balanced receipt/return journals, supplier statements, cash/bank settlement allocation, accounts-payable settlement journals, role separation and tenant-isolation smoke fixtures.

**Next:** Customer returns and post-return reversals, landed-cost allocation, transfer approval/in-transit workflow, purchase valuation review and inventory costing controls.

## Phase 4 — accounting
Chart templates, opening balances, accounting periods, journals, general ledger, trial balance, statements and accountant-reviewed tax reports.

## Phase 5 — local/cloud sync
Device identity, transactional outbox, cloud inbox, checkpoints, retries/backoff, conflict queue, reconnection and partial-failure tests.

## Phase 6 — TPE, desktop and release
Approved terminal connectors, Tauri shell, backups/restore, security review, accessibility/load tests and real retailer pilot.

AI remains deferred until operational workflows, data quality, privacy controls and operating economics are proven. Milestones require test evidence, not just screens.
