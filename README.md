# POSDZ — Smart Retail DZ

POSDZ is the working repository for Smart Retail DZ, a hybrid local-and-cloud retail operating platform for Algerian businesses.

## Product decisions
- Retail first; DZD; Arabic RTL default, French and English LTR.
- Independent PostgreSQL database per store plus a central cloud control plane.
- Responsive web administration and browser POS; a desktop shell is a later milestone.
- Configurable Algerian accounting profiles and double-entry posting.
- Manual cash, bank-transfer and TPE recording first. Provider integrations require documented and approved interfaces.
- AI is deferred beyond V1.

## Implemented foundation
- Arabic-first Next.js admin workspace with login, organisation onboarding and language selection.
- Product/category APIs and catalogue management UI.
- Cash registers, idempotent cashier sessions, cash movements and cash reconciliation.
- Branches, warehouses, derived inventory balances and idempotent count adjustments.
- Chart of accounts, effective-dated tax rules, accounting periods and sale-posting account mappings.
- Browser POS checkout vertical slice: sale, payment records, stock decrement, balanced journal, audit/outbox event and printable receipt are committed in one transaction.
- PostgreSQL tenant RLS, append-only price/stock/cash history and immutable completed sale/journal records.
- FastAPI service, exact-decimal domain calculations, Docker Compose PostgreSQL and GitHub Actions.

This is a development foundation with an initial end-to-end sale workflow, not yet a production-certified retail system. Purchase receiving, stock transfers, return documents, full accounting reports, cloud synchronisation worker, provider-certified TPE connectors, desktop packaging and formal legal/accounting approval remain unfinished.

## Local development
1. Copy .env.example to .env and use a long random development password.
2. Start PostgreSQL: docker compose up -d postgres.
3. Install frontend dependencies: pnpm install.
4. Start web: pnpm --filter @posdz/admin-web dev.
5. In backend/api, create a Python 3.14 environment, install uv sync --extra dev, then run uv run uvicorn app.main:app --reload --port 8000.
6. Apply reviewed migrations 0001–0008 using a dedicated migration role.

See docs/DEVELOPMENT.md for full instructions.

## Financial and security invariants
- Money uses exact Decimal/NUMERIC; frontend totals use integer minor units.
- A checkout commits the receipt, payment records, stock movements, journal, audit and outbox event atomically.
- Local stock history is append-only; balances are projections.
- Completed sale records and posted journals cannot be edited; correct with return/reversal documents.
- Checkout refuses to complete without an open cashier session, sufficient stock, a configured posting map and an open accounting period.
- Organisation isolation is checked in API queries and PostgreSQL RLS. Runtime credentials are not table owners and have no BYPASSRLS.
- Never store PIN, CVV, track data or full PAN.
- Do not claim tax certification, legal compliance or bank/TPE integration without current evidence and approvals.
