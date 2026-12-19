# Database migrations

Migrations are ordered SQL files. Apply with a dedicated migration identity, record the applied version in deployment tooling, and test fresh install and upgrade paths on disposable PostgreSQL 19 before shared use.

The initial schema uses PostgreSQL row-level security. The API must set transaction-local app.organization_id only after authenticating the user and verifying active organisation membership. A table owner can normally bypass RLS; application credentials must not own tenant tables and must not have BYPASSRLS.

Do not apply the initial migration to a production database until reviewed and tested by the engineering and accounting teams. Use a separate migration role for DDL and a restricted runtime role for application queries.
