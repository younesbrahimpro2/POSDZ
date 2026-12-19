---
applyTo: "apps/admin-web/**/*.{ts,tsx,css,json}"
---
# Frontend engineering rules
- Follow docs/UX_SYSTEM.md and central CSS tokens.
- Keep screens in features, reusable components in components, transport code in lib/api.
- Arabic defaults to RTL; French and English use LTR. Set both lang and dir for the selected locale.
- Mobile-first, test at 320px, tablet and desktop. No hover-only interactions.
- Use semantic HTML, explicit labels, keyboard operation, focus-visible styles and minimum 44px primary touch targets.
- Respect prefers-reduced-motion. Use exact integer/decimal formatting for financial display.
- Never hardcode live business metrics or report success before an API confirms it.
- Include loading, empty, error, retry and offline states.
- Prefer server components for static composition; keep client components focused and typed.
