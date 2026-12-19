# POSDZ — Smart Retail DZ

POSDZ is the working repository for Smart Retail DZ, a hybrid local-and-cloud retail operating platform for Algerian businesses.

## Product decisions
- Retail first; DZD; Arabic RTL default, French and English LTR.
- Independent PostgreSQL database per store plus a central cloud control plane.
- Responsive web administration and browser POS; desktop packaging is a later milestone.
- Configurable accounting profiles and double-entry posting.
- Cash, bank transfer and manual TPE payment recording. Provider integrations require documented and approved interfaces.
- AI is deferred beyond V1.

## Implemented foundation
- Arabic-first Next.js admin workspace with secure login, organisation onboarding and locale selection.
- Product/category management with effective tax-rule assignment and price history.
- Cash registers, idempotent cashier sessions, cash movements and reconciliation.
- Branches, warehouses, derived inventory balances and idempotent stock count adjustments.
- Supplier directory, idempotent purchase orders, confirmation and partial/full receipts into branch warehouses. Each receipt creates immutable line snapshots, stock ledger movements, a balanced payable journal, audit and outbox records in one transaction.
- Supplier statements and settlement allocation across multiple receipts, with cash payments from an open register session or manually referenced bank transfers. Each settlement posts a balanced accounts-payable journal and immutable allocation ledger.
- Supplier goods returns linked to original receipt lines, with quantity/on-hand checks, proportional input-tax reversal, immutable return records and accounts-payable credit journals.
- Atomic stock transfers between active warehouses in the same organisation, with source/destination balance snapshots, paired append-only stock movements and preserved weighted-average cost.
- Chart of accounts, sale-posting mappings, effective-dated tax rules and accounting periods.
- Browser POS: searchable catalogue, cart, split cash/bank-transfer/TPE payment records, atomic checkout and printable receipt. Sales history includes completed receipts, payment details, journal reference and reprint.
- Checkout coordinates sale snapshots, payment records, stock decrements, balanced journal posting, audit and outbox in one PostgreSQL transaction.
- Tenant RLS, append-only inventory/cash/price history and immutable completed sales and posted journals.
- FastAPI modular monolith, exact-decimal domain functions, local Docker Compose PostgreSQL and GitHub Actions quality gates.

This is an actively developed foundation with end-to-end sale and purchasing vertical slices. It is not yet a production-certified retail system. Customer/supplier return documents, landed-cost allocation, full statutory accounting reports, cloud synchronisation worker, provider-certified TPE connectors, desktop packaging and independent legal/accounting approval remain unfinished.

## Local development
1. Copy .env.example to .env and use a long random development password.
2. Start PostgreSQL: docker compose up -d postgres.
3. Install frontend dependencies: pnpm install.
4. Start web: pnpm --filter @posdz/admin-web dev.
5. In backend/api, create a Python 3.14 environment, install uv sync --extra dev, then run uv run uvicorn app.main:app --reload --port 8000.
6. Apply reviewed migrations 0001–0013 using a dedicated migration role.

See docs/DEVELOPMENT.md for complete instructions. See [docs/PURCHASING.md](docs/PURCHASING.md) for supplier purchasing, stock receipt and settlement workflows. See [docs/INVENTORY_TRANSFERS.md](docs/INVENTORY_TRANSFERS.md) for inter-warehouse transfers.

## Financial and security invariants
- Monetary values use Decimal/NUMERIC; frontend totals use integer minor units.
- A checkout commits the sale, payment records, stock movements, journal, audit and outbox event atomically.
- Payment splits must equal the full invoice total; transfer and TPE references are recorded manually until an approved provider connector exists.
- Inventory history is append-only; balances are derived.
- Posted journals and completed sales are immutable; use reversals/return documents for corrections.
- Checkout refuses completion without an open cashier session, branch warehouse, sufficient stock, active tax rules, configured posting accounts and an open accounting period.
- Organisation isolation is checked in API queries and PostgreSQL RLS. Runtime credentials are not table owners and have no BYPASSRLS.
- Never store PIN, CVV, track data or full PAN.
- Do not claim tax certification, legal compliance or bank/TPE integration without current evidence and approvals.
