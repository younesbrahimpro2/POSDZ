# POSDZ — Smart Retail DZ

**POSDZ** is the working repository for Smart Retail DZ, a hybrid local-and-cloud retail management and point-of-sale platform designed for Algerian retailers.

It is being developed around reliable checkout, inventory movements, purchasing, cash management, TPE payment recording, double-entry accounting and auditable local/cloud synchronisation.

## Product decisions

- Retail-first product.
- Hybrid deployment: independent local database per store plus central cloud coordination.
- Web administration and browser POS first; desktop packaging is a later milestone.
- PostgreSQL per store; cloud database for organisation-level coordination and aggregate reporting.
- Arabic (default, RTL), French and English (LTR).
- Currency: DZD.
- Configurable accounting profiles, including SCF-oriented double-entry where applicable.
- Cash, bank transfer and manual TPE recording; semi/full terminal integration only with documented and approved provider interfaces.
- AI is deliberately postponed beyond V1.

## Current repository foundation

- `apps/admin-web` — Next.js admin workspace shell with responsive layout and Arabic/French/English message catalogues.
- `backend/api` — FastAPI service with Argon2 password hashing, JWT access tokens, rotating HttpOnly refresh sessions, organisation onboarding, database-verified identity, role permission dependencies, product/category APIs, cash registers and cashier sessions, health endpoints and exact-decimal domain rules.
- `database/migrations` — PostgreSQL schema for catalogue, inventory, cash, sales, payments, purchasing, accounting, sync, devices, audit, tenant-scoped sessions/RLS, product price history and idempotent cash sessions.
- `docs/` — product scope, architecture, accounting/inventory rules, TPE boundary, UX system, security/compliance gates, roadmap and test strategy.
- `.github/instructions` — persistent engineering instructions for frontend, backend, database, security and quality.

This is still a development foundation, not a production-ready POS. Authentication and tenant-scoped sessions, product/category CRUD, price history, cash register/session operations, cash reconciliation, warehouse management and idempotent stock adjustments are implemented at the API boundary. Purchase receipts, transfers, completed checkout, sale-linked stock consumption, cloud sync worker, production accounting workflows, approved terminal connectors and desktop packaging remain planned work.

## Local development

1. Copy `.env.example` to `.env`; set independent owner/app database passwords and generate `JWT_SECRET` with `openssl rand -hex 32`.
2. Start PostgreSQL: `docker compose up -d postgres`.
3. Install web dependencies at the repository root: `pnpm install`.
4. Start the web app: `pnpm --filter @posdz/admin-web dev`.
5. In `backend/api`, create a Python 3.14 virtual environment, install `uv sync --extra dev`, then run `uv run uvicorn app.main:app --reload --port 8000`.
6. Apply reviewed SQL migrations `0001`–`0006` using the database owner/migration role; the API must connect as the restricted `posdz_app` role.

Detailed commands are in [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md).

## Engineering invariants

- Local transactions own local sales, cash sessions and inventory movements.
- Inventory history is append-only; balances are derived.
- A completed sale coordinates payments, stock movements, accounting entries and outbox event atomically.
- Sync uses immutable event IDs, transactional outbox, idempotent inbox and explicit conflict handling.
- Financial calculations use exact decimals, never binary floating-point.
- Posted journals are immutable; corrections use reversal entries.
- Enforce API authorisation and PostgreSQL RLS; runtime DB credentials must not own tables or bypass RLS.
- Never store PIN, CVV, track data or full payment-card numbers.
- Do not claim tax certification, legal compliance or bank/TPE integration without current evidence and approvals.
- No fake business metrics, demo sales or pretend integrations.

## Start here

Read [the product scope](docs/PRODUCT_SCOPE.md), [architecture](docs/ARCHITECTURE.md), [development guide](docs/DEVELOPMENT.md) and [roadmap](docs/ROADMAP.md).
