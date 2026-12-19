# Security, privacy and Algerian compliance workstream

## Technical baseline
- Argon2id password hashes, short-lived signed access tokens and revocable rotating refresh sessions.
- Refresh credentials are HttpOnly cookies; refresh/logout mutations require a double-submit CSRF token.
- Permission checks in the API and organisation isolation in all queries plus PostgreSQL RLS with FORCE RLS.
- Runtime DB role is not table owner and has no BYPASSRLS.
- Restrictive CORS, CSRF protection, rate limits, request limits, parameterised SQL and validated uploads.
- TLS, managed secrets, encrypted backups and tested restore.
- Append-only audit history for consequential financial/administrative actions.
- Data minimisation, retention/export/deletion procedures and documented cross-border data flows.

## Operational authentication requirements
- JWT_SECRET must be generated from a cryptographically secure random source and contain at least 32 bytes.
- Access tokens are short-lived; refresh tokens are rotated and their hash is stored per tenant-scoped session.
- The browser should keep the access token in memory, not localStorage. Refresh tokens must never be exposed to JavaScript.
- Configure same-site deployment or a trusted same-origin reverse proxy for the HttpOnly refresh cookie.
- Apply edge/API rate limits to registration, login and token refresh before public deployment. Repeated invalid credential attempts must be monitored.
- Provision a dedicated non-owner, non-BYPASSRLS database role for the API. Use the owner/migration role only for schema changes.

## Algeria-specific legal release gates
The product must not be marketed as officially certified or compliant until current laws, executive texts, technical specifications, publisher commitments and required approvals have been checked and completed.

The 2026 Finance Law introduced requirements related to accounting software and cash-register systems with an effective date scheduled for 1 January 2027. Treat publisher undertaking/certification and electronic accounting-file requirements as launch gates. Re-check the current Official Gazette and DGI guidance with qualified Algerian accounting/legal professionals before release.

The personal-data framework, including amendments to Law 18-07, must be reviewed before processing real customer/employee data: controller/processor roles, records, retention, data subject rights, security and international transfers. Local hosting alone does not remove obligations.

## Never
Commit credentials, production exports or personal data. Log no passwords/tokens/PIN/CVV/full PAN. Claim no certification or bank integration without actual evidence.
