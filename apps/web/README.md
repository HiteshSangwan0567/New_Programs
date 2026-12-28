# BidSutra Web Application (`apps/web`)

Built with **Next.js 15 (App Router) + React 19 + TypeScript + Vanilla CSS** (light/dark schemes, CSS custom properties, logical properties, responsive native popover navigation, container-query stacked data tables, WCAG AA contrast, and Forced Colors Mode support).

> Note: Milestone 2 intentionally uses zero-bloat Vanilla CSS per workspace preferences. You can add Tailwind/shadcn/ui later if desired.

## Routes

| Route | Purpose |
|---|---|
| `/` | Product positioning, illustrative hard-gate preview, core differentiators |
| `/dashboard` | Morning overview, demo/API status, upcoming deadlines, next actions |
| `/tenders` | Exact phrase & exclusion `<search>` + responsive accessible table |
| `/tenders/[id]` | Provenance, financial exposure cards, official source link, gated requirements |
| `/companies` | Accessible Company Intelligence Profile form (`POST /api/v1/companies`) + vault policy |
| `/matches` | Illustrative hard-gate override examples (`NOT_ELIGIBLE_ON_KNOWN_CRITERIA` vs `HUMAN_REVIEW_REQUIRED`) |
| `/saved` | Clause-linked Bid-Readiness checklist workspace |
| `/calendar` | Deadlines & certificate expiry agenda |
| `/billing` | Proposed launch pricing (`GET /api/v1/billing/plans`) + Founding Member conditions |
| `/data-sources` | Live source compliance register (`docs/04_DATA_SOURCE_REGISTER.md`) |
| `/admin` | Role-gated operator console placeholder (Milestone 3) |

## Local Development

```bash
npm install
npm run dev        # Starts on http://localhost:3000
npm run typecheck  # tsc --noEmit
npm run build      # Production build check
```

Set `NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1` when running alongside `uvicorn apps.api.main:app --reload --port 8000`.
