---
applyTo: "**/*"
---
# Quality gates
- Unit tests for domain rules; integration tests for DB/API boundaries; Playwright for user workflows.
- Verify Arabic RTL, French/English LTR, keyboard use, reduced motion, touch targets and long translated content.
- Sales, stock, payments and accounting require decimal, concurrency, idempotency, rollback and audit tests.
- Run lint, typecheck, build, tests, dependency scan and secret scan. Pin dependencies and commit lockfiles.
- Report PASS, FAIL, NOT RUN or BLOCKED accurately; never infer successful execution.
