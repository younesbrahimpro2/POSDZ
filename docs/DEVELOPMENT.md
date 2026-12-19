# Local development

## Prerequisites
Git, Docker Desktop + Compose, Node.js 24 + pnpm, Python 3.14 + uv.

## Configure
Copy .env.example to .env and replace the placeholder with a long random development-only password. Never commit .env.

## PostgreSQL
Run docker compose up -d postgres. The database is exposed only on localhost and persists in posdz_postgres_data.

## API
From backend/api create a Python 3.14 virtual environment, install with uv sync --extra dev, then run:
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

- Liveness: GET /api/v1/health/live
- Readiness: GET /api/v1/health/ready (requires reachable DB)
- OpenAPI: /docs in development only

## Web
At repo root run pnpm install then pnpm --filter @posdz/admin-web dev. Open http://localhost:3000.

## Database schema
Apply files in database/migrations in ascending order using a migration identity. The API does not mutate schema on startup. Review/test on a disposable database before any shared or production use.

## Commands
- pnpm --filter @posdz/admin-web typecheck
- pnpm --filter @posdz/admin-web lint
- pnpm --filter @posdz/admin-web build
- From backend/api: uv run pytest

## Limitations
Authentication, tenant context middleware, complete POS flows, sync worker, TPE connectors and desktop packaging are not implemented in the foundation. Do not expose the scaffold as production service.
