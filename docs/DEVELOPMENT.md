# Local development

## Prerequisites
Git, Docker Desktop + Compose, Node.js 24 + pnpm, Python 3.14 + uv.

## Configure
Copy .env.example to .env. Replace both database passwords with long random hexadecimal secrets and set JWT_SECRET using `openssl rand -hex 32`. The password in DATABASE_URL must match POSDZ_APP_PASSWORD. Never commit .env.

## PostgreSQL
Run `docker compose up -d postgres`. PostgreSQL 19 is bound to localhost and persists in `posdz_postgres_data`. On a fresh volume, the init script creates `posdz_app` as a non-owner, non-superuser, NOBYPASSRLS role. The POSTGRES_USER account is reserved for migrations and administration.

If you already have a PostgreSQL volume from an earlier scaffold without the app role, create it once as the database owner:
```sql
CREATE ROLE posdz_app LOGIN PASSWORD 'SET_THE_SAME_RANDOM_PASSWORD_AS_POSDZ_APP_PASSWORD'
  NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
```
Then continue with the grants migration below.

## Apply database migrations
Apply migrations in order as POSTGRES_USER (the migration/owner account), not as posdz_app:
```sh
psql "$DATABASE_OWNER_URL" -v ON_ERROR_STOP=1 -f database/migrations/0001_core_schema.sql
psql "$DATABASE_OWNER_URL" -v ON_ERROR_STOP=1 -f database/migrations/0002_identity_sessions.sql
psql "$DATABASE_OWNER_URL" -v ON_ERROR_STOP=1 -f database/migrations/0003_runtime_role_and_user_rls.sql
psql "$DATABASE_OWNER_URL" -v ON_ERROR_STOP=1 -f database/migrations/0004_product_price_history.sql
psql "$DATABASE_OWNER_URL" -v ON_ERROR_STOP=1 -f database/migrations/0005_cash_session_integrity.sql
psql "$DATABASE_OWNER_URL" -v ON_ERROR_STOP=1 -f database/migrations/0006_stock_policy.sql
```
The API connects through DATABASE_URL as posdz_app. Do not grant that role table ownership, SUPERUSER or BYPASSRLS.

## API
From backend/api, create a Python 3.14 virtual environment, install with `uv sync --extra dev`, then run:
```sh
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
- Liveness: GET /api/v1/health/live
- Readiness: GET /api/v1/health/ready
- Development OpenAPI: /docs

## Web
At repo root run `pnpm install` then `pnpm --filter @posdz/admin-web dev`. Open http://localhost:3000.

## Accounting configuration endpoints
- GET/POST/PATCH /api/v1/accounting/accounts — organisation chart of accounts.
- GET/PUT /api/v1/accounting/mapping — payment, revenue, tax, inventory and COGS posting map.
- GET/POST /api/v1/accounting/tax-rules — effective-dated organisation tax rules.
- GET/POST /api/v1/accounting/periods — non-overlapping accounting periods.

## Sales and POS endpoints
- POST /api/v1/sales/checkout — atomically finalises a sale, captures manual payment records, decrements stock, posts a balanced journal and emits audit/outbox events. Requires `Idempotency-Key`.
- GET /api/v1/sales and GET /api/v1/sales/{id} — recent completed sales and receipt details.

## POS sales endpoints
- POST /api/v1/sales/checkout — atomic checkout; requires Idempotency-Key, open cashier session, branch warehouse, sufficient stock, mapped accounts and an open accounting period.
- GET /api/v1/sales — recent completed sales.
- GET /api/v1/sales/{id} — completed receipt and payment detail.

The current checkout supports one or more cash/bank-transfer/TPE payment rows in the API. The browser POS currently submits one selected payment method per sale. Bank transfer and TPE are manually recorded after the cashier verifies the external reference; this is not a bank-provider integration.

## Accounting configuration
- GET/POST/PATCH /api/v1/accounting/accounts
- GET/PUT /api/v1/accounting/mapping
- GET/POST /api/v1/accounting/tax-rules
- GET/POST /api/v1/accounting/periods

## Inventory endpoints currently implemented
- GET /api/v1/branches — list branches available to the signed-in organisation.
- GET/POST /api/v1/inventory/warehouses — list/create warehouses.
- GET /api/v1/inventory/balances — current balances derived from the append-only movement ledger.
- GET /api/v1/inventory/movements — recent inventory movement history.
- POST /api/v1/inventory/adjustments — record a reasoned, idempotent stock count adjustment. Requires `Idempotency-Key`; negative stock is rejected by default.

The inventory adjustment API serializes adjustments for the same product using a row lock. It does not yet implement purchase receipts, stock transfers or stock decrement from a completed sale.

## Authentication and operations endpoints currently implemented
- POST /api/v1/auth/organizations — atomic organisation, first branch, owner account and audit/outbox creation.
- GET/POST /api/v1/cash/registers — list or create cash registers.
- GET /api/v1/cash/sessions/open — list active cashier sessions.
- POST /api/v1/cash/sessions/open — open an idempotent cash session (`Idempotency-Key` required).
- POST /api/v1/cash/sessions/{id}/movements — record cash-in/out, float or cash-drop (idempotency key required).
- POST /api/v1/cash/sessions/{id}/close — reconcile counted closing cash against expected balance.
- POST /api/v1/auth/login — email/password plus organisation ID; issues a short-lived access token and HttpOnly refresh cookie.
- POST /api/v1/auth/refresh — rotates the refresh token and CSRF token.
- POST /api/v1/auth/logout — revokes the refresh session.
- GET /api/v1/auth/me — returns the authenticated identity and active organisation.

Keep the access token in application memory. Refresh uses the HttpOnly cookie and X-CSRF-Token header. A production deployment needs a same-site API/reverse-proxy arrangement and edge rate limiting for registration/login.

## Commands
- `pnpm --filter @posdz/admin-web typecheck`
- `pnpm --filter @posdz/admin-web lint`
- `pnpm --filter @posdz/admin-web build`
- From backend/api: `uv run ruff check app tests`
- From backend/api: `uv run pytest`

## Current limitations
The first warehouse and stock-adjustment workflows are implemented. Purchase receipts, transfers, sale-linked stock decrements, the complete checkout/payment lifecycle, accounting posting, cloud synchronisation, TPE connectors and desktop packaging are not yet implemented. This is an evolving development foundation, not a production-ready retail system.
