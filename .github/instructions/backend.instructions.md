---
applyTo: "backend/api/**/*.py"
---
# Backend engineering rules
- Use FastAPI routers, Pydantic request/response schemas and explicit application services.
- Validate all external input; always use parameterised database operations.
- Authenticate protected endpoints and authorise each action server-side.
- Derive organisation scope from verified membership, not an untrusted browser-supplied tenant ID.
- Use bounded pagination, stable error payloads and generic client errors; do not leak SQL or stack traces.
- Financial writes require idempotency keys persisted in the same transaction.
- Use transactional outbox rather than best-effort post-commit network calls.
- Set PostgreSQL tenant context transaction-locally only after membership validation.
- Use Decimal/Numeric values for money. Add duplicate, concurrent, rollback and tenant boundary tests.
