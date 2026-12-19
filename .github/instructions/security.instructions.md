---
applyTo: "**/*"
---
# Security and privacy
- Deny by default; least privilege at every trust boundary.
- Treat tenant IDs, role claims, prices, taxes and payment results as untrusted until server-verified.
- Secrets belong in environment/secret manager only; never NEXT_PUBLIC or committed config.
- Use Argon2id, short-lived revocable sessions, CSRF protection for cookie-authenticated mutations, restrictive CORS and rate limits.
- Validate uploads/URLs and encode output. Add SSRF protections before remote fetch functionality.
- Audit consequential operations while excluding passwords, tokens, PIN, CVV and full card numbers.
- Minimise personal data; define retention, export, deletion, encrypted backups and cross-border transfer controls.
- Never label the system certified, compliant or secure without independent evidence.
