---
applyTo: "database/**/*.{sql,md}"
---
# Database engineering rules
- Use UUID identifiers and explicit organisation scope for tenant-owned records.
- Use composite foreign keys to prevent cross-organisation references.
- Inventory movements and posted journals are immutable history.
- Use NUMERIC for money and quantities with deliberate scales; TIMESTAMPTZ for UTC instants.
- Tenant tables require RLS. API sets app.organization_id transaction-locally after verifying membership.
- Runtime credentials must not own tables or have BYPASSRLS; verify policies with that role.
- Keep migrations versioned and test fresh install plus upgrade paths on disposable PostgreSQL.
- Index from observed query patterns; validate expensive plans with EXPLAIN (ANALYZE, BUFFERS).
