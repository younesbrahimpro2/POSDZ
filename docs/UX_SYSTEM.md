# POSDZ UX and design system

## Visual direction
A composed operational interface: deep evergreen/ink navigation, warm neutral work surfaces, restrained teal primary actions and amber only for attention. Dense business data must remain legible and calm. Avoid generic gradient-heavy SaaS templates.

## Tokens
- ink #172B2A; forest #174E43; teal #247B69; mint #E4F1EB
- canvas #F4F5F1; surface #FFFFFF; line #E3E8E3
- text #1D2927; muted #66736F; attention #A76518; danger #B43B35
- 8px spacing rhythm; 10–18px component radii; soft restrained elevation.
- System UI with Arabic-capable fallbacks; tabular numerals for money and quantities.
- Lucide outline icons; icon-only controls require an accessible label.

## Localisation
Arabic defaults to RTL with correct reading and directional affordances. French/English use LTR. Use full locale messages, not sentence fragments. Format dates, quantities and DZD per locale.

## Responsive
- 320–599px: one column, compact nav drawer, full-width primary actions, clear horizontal scroll for wide tables.
- 600–1023px: collapsible sidebar/rail, two-column cards where useful.
- 1024px+: persistent navigation and readable dashboard grid.
- POS touch actions are large and never hover-only.

## Interaction and accessibility
All controls have visible focus and relevant pressed/disabled/loading states. Data workflows have loading, empty, error, retry and success feedback. Respect reduced motion. Verify real text/surface contrast against WCAG 2.2 AA; tokens alone are not proof.
