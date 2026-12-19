# POSDZ — Smart Retail & Point of Sale for Algeria

POSDZ is the working repository for **Smart Retail DZ**, a hybrid local-and-cloud retail operations platform for Algerian businesses.

The product is being built around reliable checkout, inventory movements, purchasing, cash management, TPE payment recording, and double-entry accounting. The first release deliberately excludes AI features; AI may be considered only after the operational core is stable.

## Product decisions

- Market: retail first.
- Deployment: hybrid — a local store node plus a central cloud control plane.
- Data: a separate PostgreSQL database per store; a central cloud database for organisation-wide coordination.
- POS: browser POS first, with a desktop shell planned around the same POS experience.
- Back office: web administration.
- Languages: Arabic (default, RTL), French and English (LTR).
- Currency: DZD.
- Accounting: configurable Algerian accounting profiles, including SCF-oriented double-entry where applicable.
- Payments: cash, bank transfer and TPE recording; semi/full terminal integrations only when a documented, approved provider interface is available.
- AI: postponed beyond V1.

## Repository layout

- `apps/admin-web` — responsive administration and browser POS workspace.
- `backend/api` — FastAPI modular monolith.
- `database/migrations` — versioned PostgreSQL schema changes.
- `docs/` — product, architecture, accounting, payments, security and UX decisions.
- `.github/instructions` — durable engineering instructions for coding agents and contributors.

## Local development

1. Copy `.env.example` to `.env` and replace all development secrets.
2. Start PostgreSQL: `docker compose up -d postgres`.
3. Install the web workspace with pnpm and run `pnpm --filter @posdz/admin-web dev`.
4. Create a Python 3.14 environment in `backend/api`, install the project dependencies, then run the API with Uvicorn.
5. Apply database migrations before connecting operational workflows.

The exact commands and environment variables are maintained in `docs/DEVELOPMENT.md`. Never commit `.env`, credentials, customer data, payment card data or production exports.

## Engineering rules

- Local transactions are the source of truth for in-store sales, cash sessions and stock movements.
- Use an append-only inventory ledger; do not treat a mutable quantity field as the sole source of stock truth.
- A completed sale, its payment records, stock movements, accounting entry and outbox event must commit atomically.
- Use idempotency keys for retried writes and immutable event IDs for synchronization.
- Posted accounting entries are corrected by reversals, never silent edits or deletion.
- Enforce authentication, server-side authorization and organisation isolation in the API and database.
- Never store PIN, CVV or full payment-card numbers.
- Do not claim tax certification, legal compliance or a bank/TPE integration before the applicable evidence and approvals exist.
- All user-facing controls must work; no fake metrics, fake server-health labels or pretend integrations.

## Current status

This repository has just been initialized. The initial commit establishes the architecture and engineering baseline. Operational modules will be delivered as tested vertical slices rather than as a large unverified mockup.
