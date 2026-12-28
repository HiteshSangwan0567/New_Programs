# 11 — Product Roadmap, Antigravity Build Sequence & GTM

## 1. Strategic Layering

- **Layer 1 — Launch (v1):** Tender Discovery + AI Analysis + Company Profiles + Eligibility Matching + Email Alerts (IT & Consultancy · Maharashtra + CPPP · English).
- **Layer 2 — Differentiation:** Corrigendum Change Intelligence + Bid-Readiness Workspace + Buyer & Competitor Historical Awards + GeM / Civil / Electrical expansion + Hindi/Marathi UI.
- **Layer 3 — Scale:** Procurement Intelligence APIs + International Portals (`SAM.gov`, `TED`, `Find a Tender`, `UNGM`, `World Bank`, `ADB`) + Company Capability Graph + White-label Consultant Alerts.

## 2. 180-Day Six-Stage Plan

| Stage | Days | Focus | Exit Deliverable |
|---|---|---|---|
| 1. Validation | 1–14 | Interview 15–20 prospects (IT, consultancy, civil), audit 5 competitors, validate permitted source access, secure 3 paid pilot commitments | Validated PRD & access register |
| 2. SaaS Foundation | 15–30 | Supabase schema/migrations, Auth, org/company profiles, entitlements, Next.js dashboard & search shell | Functional SaaS shell |
| 3. Tender Data Engine | 31–55 | First & second permitted connectors (CPPP + Maharashtra), normalisation, dedup, ingestion monitoring, search | Verified tender discovery |
| 4. AI Intelligence | 56–80 | PyMuPDF + OCR, taxonomy extraction, eligibility engine, evidence UI, 100-doc gold-standard eval | Tender intelligence engine |
| 5. Customer Experience | 81–110 | Matching feed, saved searches, deadline calendar, amendment monitoring, daily Resend digest, Razorpay billing | Paid beta |
| 6. Commercial Launch | 111–180 | Onboard first 10–20 paying customers, SEO vertical pages, referrals, annual plans, retention tuning | Commercially validated SaaS |

## 3. Antigravity Task-by-Task Build Sequence (15 Steps)

Review one milestone at a time — never build all subsystems in one pass.

| Step | Task | Acceptance Criteria | Status |
|---|---|---|---|
| 1 | Project architecture & specs | 11 docs, schema specs, repo scaffold validated | **Done (M1)** |
| 2 | Database & migrations | `0001`/`0002`/seeds verified on Postgres 16 + `pgvector` + RLS test suite (`database/tests/test_rls_isolation.sql`); Supabase push pending | **Verified locally (M2)** |
| 3 | Authentication | HS256 JWT + `POST /auth/profile` + `GET /auth/me` + `TenantContext` tested; Supabase JWKS/UI flow pending | **API Done (M2)** |
| 4 | Company profiles | CRUD + experience + certs + vault path/501 guards isolated per org | **API + Form Done (M2)** |
| 5 | Dashboard & app shell | Responsive Next.js 15 routes (`/`, `/dashboard`, `/tenders`, `/companies`, `/matches`, `/saved`, `/calendar`, `/billing`, `/data-sources`, `/admin`) | **Done (M2)** |
| 6 | Tender model | Canonical dedup (4-tier, no blind title merge), quality score (0–100, deadline cap), `is_demo` separation | **Done (M3)** |
| 7 | Source connector | Idempotent ingestion pipeline, `FixtureConnector`, manual importer, 5 admin QA routes; CPPP/MH live fetch gated on ToS sign-off | **Pipeline Done (M3)** |
| 8 | Tender search | Exact/exclusion filters + pagination + provenance + `/documents` endpoint (Postgres FTS verified in SQL suite) | **Done (M3)** |
| 9 | Document extraction | Classifier, INR parser, cache, budget breaker, OCR cap, conflicts, eval harness, `/analyse` & `/extraction`; live LLM/PDF wiring pending creds | **Core Done (M4)** |
| 10 | Eligibility engine | Live API wired to deterministic `PASS`/`FAIL`/`UNKNOWN`/`REVIEW` + overrides | **Done (M2/M4)** |
| 11 | Notifications | Daily HTML-escaped digest builder, dedup keys, `/notifications` routes; live Resend key pending | **Core Done (M5)** |
| 12 | Amendments | Field-diff worker & idempotent subscriber alerts (`workers/amendments/diff.py`) | **Done (M5)** |
| 13 | Billing | Server-priced `/checkout` & HMAC-SHA256 idempotent `/webhooks/razorpay`; live Razorpay keys pending | **Core Done (M5)** |
| 14 | Testing | Spec validator, ruff, pytest (all 48/48 OpenAPI ops), Postgres 16 RLS SQL suite, Next.js build + CI workflow | **Done (M6)** |
| 15 | Deployment | Non-root API Dockerfile, Compose, CI, `/security` & `/about` pages; live cloud deploy + legal/ToS review pending founder | **Ready (M6)** |

## 4. Founder Weekly Schedule (~11 hrs/week)

| Day | Allocation | Focus |
|---|---|---|
| Mon, Tue, Thu | 5 hrs total | Product development (Antigravity milestones) |
| Wed | 3 hrs | Customer discovery & outreach (split with Sat) |
| Fri | 2 hrs | Testing, data quality QA, extraction audits |
| Sat | — | Customer calls, LinkedIn demos, product review |
| Sun | 1 hr (optional) | Planning, admin, compliance |

## 5. Pricing & Unit Economics Hypotheses (Exclude GST)

| Plan | Monthly | Annual | Key Entitlements |
|---|---|---|---|
| `free` | ₹0 | ₹0 | Limited discovery, 5 saved tenders, basic filters, no AI extraction |
| `starter` | ₹999 | ₹9,999 | Saved searches, daily email alerts, 1 profile, limited summaries |
| `professional` *(target)* | ₹2,499 | ₹24,999 | Full AI extraction, eligibility engine, corrigendum monitoring, checklist, digest |
| `team` | ₹4,999 | ₹49,999 | Multiple users & profiles, shared workspace, assignments, exports |
| *Founding Member* | — | ₹9,999/yr | First 20 customers (sell only once covered features & sources are live) |

### Revenue Target Math (₹3–5 lakh MRR)
- Blended ARPU ₹2,499 → 120 customers ≈ ₹3.00L MRR · 160 ≈ ₹4.00L MRR · 200 ≈ ₹5.00L MRR.
- Illustrative ₹5L mix: 50 Starter (₹49,950) + 100 Professional (₹2,49,900) + 50 Team (₹2,49,950) = **₹4,99,800 MRR**.
- Track real metrics post-launch: Gross Margin (target 75–85%), Monthly Churn (< 4%), CAC (< ₹2,500), LTV/CAC (> 3), Annual share (> 40%), Trial-to-Paid (10–20%).

## 6. First 100-Prospect GTM Split & Channels

- Prospecting order: 30 IT companies · 25 management consultancies · 25 civil contractors (waitlist for Phase 2) · 20 tender consultants.
- Organic channels (zero paid ads within ₹10,000 budget): LinkedIn weekly RFP breakdown demos, source-verified vertical SEO pages, short YouTube RFP tutorials, weekly sector email digest, referral commissions, MSME association & consultant partnerships.

## 7. Day 1–14 Execution Checklist

1. Day 1: Repo & environment initialized (`HiteshSangwan0567/New_Programs`).
2. Day 2: PRD, architecture, schema specs reviewed (`docs/01`–`11`).
3. Day 3: Competitor audit (BidAssist, TenderTiger, TenderKosh, Tenderkart).
4. Day 4: Interview 3 IT companies bidding on govt tenders.
5. Day 5: Interview 3 PMU/PMC/DPR consultancies.
6. Day 6: Interview 3 civil/infrastructure contractors (validate Phase 2 pull).
7. Day 7: Confirm pricing sensitivity & primary beachhead wording.
8. Day 8: Deploy Supabase schema (`0001` + `0002` + `001` seed).
9. Day 9: Wire Supabase Auth + tenant isolation tests.
10. Day 10: Build dashboard, tender list, filters & detail UI in `apps/web`.
11. Day 11: Complete legal/terms review for CPPP & Maharashtra eTender (`04_DATA_SOURCE_REGISTER.md`).
12. Day 12: Enable first permitted connector / authorised feed ingestion.
13. Day 13: Run extraction prototype against sample permitted PDFs with page refs.
14. Day 14: Demo live workflow and ask for 3 paid pilot commitments.

## 8. Key Risks & Mitigations

| Risk | Severity | Mitigation |
|---|---|---|
| Incomplete coverage | High | Disclose active portals explicitly; expand incrementally |
| Portal access restrictions | High | Register compliance gate; licensed feeds/manual links fallback |
| Wrong AI extraction | Critical | Page-level evidence, non-inference rules, deterministic validation |
| Missed amendments | Critical | Priority rechecks near deadlines where permitted |
| Weak conversion | High | Paid pilot conversations before heavy feature work |
| High AI API cost | Medium | SHA-256 caching, plan metering, ₹2,000 budget breaker |
| Tenant document leakage | Critical | RLS + private buckets + signed URLs + IDOR tests |
