# POSDZ engineering contract

Read relevant files under .github/instructions before editing a subsystem.

## Product invariants
- Algerian retail first. DZD currency; Arabic default RTL, French and English LTR.
- Hybrid deployment: independent local database per store, central cloud control plane.
- AI is out of scope for V1. Browser POS first; desktop wrapper later.
- Cash, transfer and manual TPE recording are in scope. Semi/full terminal integration requires documented provider APIs and approval.
- Never fabricate business metrics, seeded sales, integrations or infrastructure status.

## Domain integrity
- Modular monolith initially; separate deployables only when measured need justifies it.
- Local DB is authoritative for local sales, cash sessions and inventory movements.
- Financial amounts use exact NUMERIC/Decimal, never binary floating-point.
- Inventory history is append-only; balances are derived projections.
- Sale, payments, stock movements, accounting posting and outbox event commit atomically where required.
- Posted journals are immutable; corrections use reversal entries.
- Sync uses transactional outbox, idempotent inbox, immutable event IDs and explicit conflict handling. Never last-write-wins financial history.

## Security
- Argon2id password hashes; secure revocable sessions.
- Server-side authorization on every protected operation; tenant isolation in application queries and PostgreSQL RLS.
- Runtime DB roles must not own tenant tables or have BYPASSRLS.
- Secrets never enter source code or browser bundles.
- Never store PIN, CVV, track data or full PAN.
- Keep audit records for consequential operations without logging secrets or unnecessary personal data.
- No certification, legal compliance or bank integration claims without evidence and approvals.

## Frontend
- Responsive from 320px to large desktop; Arabic RTL and French/English LTR.
- Use shared design tokens/components, semantic controls, visible focus, accessible labels and reduced-motion support.
- Every visible control needs a real action and loading/error/empty/success feedback where appropriate.

## Database and verification
- Versioned reviewed migrations; never edit a migration already applied in a shared environment.
- Use constraints, composite tenant-aware foreign keys, idempotency keys and evidence-based indexes.
- Test cross-tenant access using a non-owner runtime role.
- Report tests as PASS, FAIL, NOT RUN or BLOCKED. Never claim unexecuted tests passed.
