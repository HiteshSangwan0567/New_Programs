# 10 — Deployment & Operations Guide

Designed to stay strictly within the **₹10,000 initial budget** until paying customers justify upgrades.

## 1. ₹10,000 Budget Allocation & Hosting Strategy

| Item | Allocation | Initial Choice (Zero/Low Cost Tier) |
|---|---|---|
| Domain & branding | ₹1,000 | Single `.in` / `.com` domain + DNS via Cloudflare Free |
| Hosting & deployment | ₹1,000 | Supabase Free Tier (Postgres + Auth + Storage), Vercel Hobby or Cloudflare Pages for Next.js (check commercial-use terms before charging — upgrade only when revenue starts), low-cost single container host (e.g., Render/Railway/Fly/Cloud Run) for FastAPI |
| AI API experimentation | ₹2,000 | Provider-abstracted LLM API with hard monthly cap (`LLM_MONTHLY_BUDGET_INR=2000`) & extraction caching |
| Email & notifications | ₹500 | Resend free/starter tier + custom DNS SPF/DKIM/DMARC |
| Marketing & outreach | ₹1,000 | Organic content, LinkedIn demos, email digests |
| Contingency | ₹4,500 | Reserve for unexpected storage, data-provider trial, or legal review |
| **Total Ceiling** | **₹10,000** | Do not upgrade infra before active users & revenue |

> Note: Check free-tier commercial-use limits, sleep/cold-start policies, and region latency (prefer Mumbai `ap-south-1` / Singapore where available) at actual signup time.

## 2. Environments

| Env | Purpose | Demo Data (`is_demo`) | Connectors Enabled |
|---|---|---|---|
| `local` | Developer workstation | `true` | `false` |
| `staging` | Pre-release QA, RLS & webhook tests | `true` (labelled) | Only after legal review |
| `production` | Paying customers | **`false` (never load `002_dev_demo_data.sql`)** | Only approved sources |

## 3. Initial Provisioning Checklist (Milestone 2+)

1. Create Supabase project (Mumbai `ap-south-1` if available); enable `pgvector` (`vector`) and `pgcrypto` extensions.
2. Create private Storage buckets: `tender-documents-private` and `company-documents-private` (public access **OFF**).
3. Apply database migrations in strict order:
   - `database/migrations/0001_initial_schema.sql`
   - `database/migrations/0002_rls_policies.sql`
   - `database/seed/001_seed_plans_and_sources.sql`
   - *(Staging/local only)* `database/seed/002_dev_demo_data.sql`
4. Set environment variables from `.env.example` into hosting secret managers (never commit `.env`).
5. Configure DNS records: `A`/`CNAME` for web/api, plus Resend SPF/DKIM/DMARC TXT records.
6. Register Razorpay webhook URL (`https://api.<domain>/api/v1/webhooks/razorpay`) and copy signing secret into `RAZORPAY_WEBHOOK_SECRET`.
7. Configure Sentry DSN for FastAPI and Next.js with low traces sample rate (`0.05`).
8. Schedule cron triggers (GitHub Actions / managed cron calling signed internal worker job endpoint) for daily digest and permitted connector checks.

## 4. Database Backup & Recovery

- Rely on daily managed Postgres backups once on paid Supabase tier; while on free tier, run weekly encrypted `pg_dump` to founder-owned off-host backup before schema changes.
- Always take a snapshot before running any destructive migration.
- Practice one restore test onto staging before onboarding paying customers.

## 5. Rollback Procedure

- **API / Web:** Redeploy previous immutable container/build tag.
- **Database:** Write forward-fix migrations where possible; keep migrations additive (add nullable columns first, backfill, enforce `NOT NULL` later). Only restore snapshot as last resort during incident.
- **Connector runaway:** Immediately flip `is_enabled = false` in `data_sources` and env flag (`*_CONNECTOR_ENABLED=false`).
- **AI cost spike:** Lower `LLM_MONTHLY_BUDGET_INR` or set worker extraction pause flag; search and existing cached analyses keep functioning.

## 6. Monitoring Alerts (Minimum Viable)

- API `5xx` rate spike or `/api/v1/health` downtime (Sentry + free uptime check).
- `ingestion_runs` consecutive failures ≥ 2.
- `billing_webhook_events` where `processed_at IS NULL` older than 15 minutes.
- Daily email digest bounce/failure rate > 2%.
- Monthly LLM spend crossing 50%, 80%, and 100% of `LLM_MONTHLY_BUDGET_INR`.
