# Security, privacy and Algerian compliance workstream

## Technical baseline
- Argon2id password hashes, short-lived revocable sessions and least privilege.
- Permission checks in the API and organisation isolation in all queries plus PostgreSQL RLS.
- Runtime DB role is not table owner and has no BYPASSRLS.
- Restrictive CORS, CSRF protection for cookie-authenticated writes, rate limits, request limits, parameterised SQL and validated uploads.
- TLS, managed secrets, encrypted backups and tested restore.
- Append-only audit history for consequential financial/administrative actions.
- Data minimisation, retention/export/deletion procedures and documented cross-border data flows.

## Algeria-specific legal release gates
The product must not be marketed as officially certified or compliant until current laws, executive texts, technical specifications, publisher commitments and required approvals have been checked and completed.

The 2026 Finance Law introduced requirements related to accounting software and cash-register systems with an effective date scheduled for 1 January 2027. Treat publisher undertaking/certification and electronic accounting-file requirements as launch gates. Re-check the current Official Gazette and DGI guidance with qualified Algerian accounting/legal professionals before release.

The personal-data framework, including amendments to Law 18-07, must be reviewed before processing real customer/employee data: controller/processor roles, records, retention, data subject rights, security and international transfers. Local hosting alone does not remove obligations.

## Never
Commit credentials, production exports or personal data. Log no passwords/tokens/PIN/CVV/full PAN. Claim no certification or bank integration without actual evidence.
