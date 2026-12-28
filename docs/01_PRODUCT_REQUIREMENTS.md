# 01 — Product Requirements Document (PRD)

**Product:** BidSutra — *Every opportunity. Understood. Before the deadline.*  
**Version:** 1.0 (Milestone 1 Baseline)  
**Launch Configuration:** IT & Software + Consultancy (PMU, PMC, DPR) · Maharashtra + Central Government (CPPP) · English first (i18n-ready)

## 1. Problem Statement & Positioning

Existing Indian tender portals answer *"What tenders are available?"*. BidSutra competes on the **intelligence layer**, answering:

1. Which tenders are relevant to my company?
2. Which ones can I potentially qualify for?
3. Why do I qualify, fail, or need review?
4. What documents do I need (and which are already on file vs missing/expired)?
5. What is the financial exposure (estimated value, EMD, tender fee, PBG)?
6. What is the submission deadline (plus pre-bid and opening dates)?
7. Has the tender changed (corrigenda / amendments)?
8. What should I do next?

Positioning: **AI-powered Tender Intelligence & Bid Readiness — Discover. Analyse. Qualify. Prepare.**

## 2. Target Customers (v1 Launch Verticals)

| Segment | Primary Needs | v1 Priority |
|---|---|---|
| IT & Software companies | Application dev, cloud, cybersecurity, AMC, system integration tenders; ISO/CMMI/OEM checks | **Primary (Launch)** |
| Management consultancies | PMU, PMC, DPR, advisory, MIS, M&E tenders; key expert CVs & turnover criteria | **Primary (Launch)** |
| Tender consultants | Managing multiple client company profiles & deadline trackers | Secondary (Team plan) |
| Civil & infrastructure contractors | Works, BOQ, EMD, machinery, class registrations | Phase 2 (taxonomy extensible) |
| Electrical contractors / GeM suppliers / small manufacturers | Category-specific portals & product catalogs | Phase 2 |

## 3. Core Principles

1. **Source-verified information** — every tender retains original portal, reference number, official URL, publication date, and last verification timestamp.
2. **Evidence-backed AI extraction** — every extracted field and requirement links to document version, page number, clause reference, and verbatim quote.
3. **Explainable eligibility matching** — deterministic mandatory pass/fail gates override weighted scoring. Never claim legal eligibility.
4. **Accurate deadline & amendment monitoring** — more frequent rechecks near closing dates where permitted by source policy.
5. **Secure company document management** — strict org-level isolation and private signed URLs only.
6. **Self-service SaaS** — automated onboarding, alerts, and Razorpay billing (no manual bid-consulting operations).

## 4. Product Modules & Release Scope

| Module | MVP (Layer 1) | Phase 2 (Layer 2) | Phase 3 (Layer 3) |
|---|---|---|---|
| M1: Tender Discovery Engine | FTS + filters (geo, dept, sector, value, type, deadline, status, org, ref no), exclusions, saved searches | Semantic similarity search, saved alert rules | Multi-country search |
| M2: Company Intelligence Profile | Single org profile, turnover, experience, certifications, private doc vault with expiry dates | Multiple profiles (Team), capability graph | Partner/JV profile matching |
| M3: AI Tender Document Intelligence | NIT/RFP/corrigendum extraction into validated JSON with page/clause evidence | Full BOQ parsing, table extraction QA | Multilingual OCR (Hindi/Marathi+) |
| M4: Eligibility Matching Engine | Hard gates (`PASS`/`FAIL`/`UNKNOWN`/`REVIEW`) + weighted 100-pt score | JV/consortium & complex sub-clause rules | Historical win-likelihood signals |
| M5: Tender Change Intelligence | Manual/scheduled recheck, version hash diff, field-level change events, email alerts | Clause-by-clause semantic diff | Real-time webhooks |
| M6: Bid-Readiness Workspace | Mandatory doc checklist, missing/expiring flags, compliance matrix, task assignment | Technical response outline builder | Exportable bid packs |
| M7: Buyer & Competitor Intelligence | — | Awarded contracts, buyer cadence, observed bid values (clearly typed) | Market pricing benchmarks |
| M8: Automated Daily Intelligence | Daily morning email digest (Resend) | WhatsApp alerts (opt-in paid) | Slack/Teams/API feeds |

## 5. Screens & User Journeys

### 5.1 Public Marketing & Discovery Routes
- `/` — Product positioning, core differentiators, sample *illustrative* tender analysis, disclaimers, CTA.
- `/tenders` — Public read-only discovery with filters (disclosure banner: "Current coverage: Maharashtra eTender & CPPP").
- `/tenders/[id]` — Public summary, official source link, verification badge, gated deep AI analysis CTA.
- `/solutions/it-tenders`, `/solutions/consultancy-tenders`, `/solutions/maharashtra-tenders` — Segment landing pages.
- `/pricing` — Free, Starter, Professional, Team + Founding Member offer (when features live).
- `/data-sources` — Live source coverage register, refresh targets, official links, honesty statement.
- `/security` — Privacy, DPDP readiness, encryption, tenant isolation overview.
- `/about`, `/help` — Credibility, contact, self-service docs, legal disclaimers.

### 5.2 Authenticated Workspace Routes (`apps/web/app/`)
1. **Onboarding & Auth (`/login`, `/signup`, `/onboarding`)**: Supabase Auth (email/password + magic link / Google optional) → create Organisation → Company Profile step wizard (basic info, turnover/experience, certifications, upload key docs).
2. **Dashboard (`/dashboard`)**: Morning summary cards (New matching, Closing in 7 days, Corrigenda detected, Missing/expiring company docs), priority action feed, data freshness stamp.
3. **Tender Search (`/tenders`)**: Faceted sidebar filters, exact phrase & exclusion operators (`"PMU" -hardware`), sort by relevance/deadline/value, data quality badge (`Verified`, `Partial`, `Demo`), quick save.
4. **Tender Detail & Intelligence (`/tenders/[id]`)**: Header (buyer, ref no, source link, quality score, last verified), Financial exposure cards (Est. value, EMD, Fee, PBG), Timeline bar, Tabs: *Overview*, *Requirements & Evidence* (side-by-side quote + page ref), *Eligibility Assessment* (for selected company), *Amendments History*, *Bid-Readiness Checklist*, *Documents*.
5. **Company Profile & Vault (`/companies`, `/companies/[id]`)**: Structured attributes (INR turnover by FY, employee count, sector tags, states), Past Projects ledger (work order value, client, completion date), Certifications (number, issuer, validity/expiry), Private Document Vault (signed URL upload/preview, never public).
6. **Matches (`/matches`)**: Filter by decision (`POTENTIAL_MATCH`, `HUMAN_REVIEW_REQUIRED`, `NOT_ELIGIBLE_ON_KNOWN_CRITERIA`), weighted score breakdown, hard-gate flags, one-click human confirmation override (logged to audit trail).
7. **Saved Tenders & Bid-Readiness (`/saved`, `/saved/[tenderId]`)**: Stage status (`Evaluating`, `Go`, `Preparing`, `Submitted`, `No-Go`), compliance matrix, auto-matched vs missing company docs, internal task assignee & due date, final pre-submission checklist.
8. **Calendar (`/calendar`)**: Month/agenda view of pre-bid meetings, query deadlines, submission deadlines, opening dates, certificate expiries; `.ics` export (Phase 2).
9. **Notifications (`/notifications` + preferences)**: Digest schedule, alert triggers (new match, deadline T-7/T-3/T-1, corrigendum on saved tender), delivery history.
10. **Billing & Entitlements (`/billing`)**: Current plan, usage meters (AI analyses used/limit, saved tenders, profiles, seats), Razorpay checkout, GST-ready invoice metadata.
11. **Admin Console (`/admin`)**: Role-gated (`platform_admin`): source connector status/failures, ingestion runs, duplicate merge queue, extraction confidence QA, demo-data flag inspection.

### 5.3 Primary User Journeys
- **J1 — First Value (IT Vendor):** Sign up → complete ABC Tech profile (₹8 Cr turnover, ISO 9001/27001, Maharashtra) → see matched active IT tenders → open one → inspect page-linked turnover/experience clause → save & receive checklist.
- **J2 — Daily Morning Review (Consultancy):** Open daily digest email → click newly amended PMC tender → view side-by-side deadline & EMD change → reassign compliance task → verify on official source link.
- **J3 — Disqualification Prevention:** Tender shows `84/100` semantic/sector score but `FAIL` on mandatory ₹15 Cr average turnover → system labels `NOT_ELIGIBLE_ON_KNOWN_CRITERIA` and surfaces exact clause/page so founder skips wasted effort.

## 6. Explicit v1 Non-Goals

- Automated bid submission or digital signature (DSC) integration.
- Claiming all-India or GeM coverage at launch.
- Guaranteed legal/eligibility determinations.
- Unauthorised scraping, CAPTCHA bypassing, or login circumvention.
- WhatsApp alerts in MVP (deferred until PMF covers provider cost).
- Generic open-ended RAG chatbot without structured evidence.
- Multi-language UI (Hindi/Marathi) in v1 (database columns remain locale-ready).

## 7. Mandatory Product Disclaimers

Must appear in footer, tender detail view, eligibility report, and Terms of Service:
- BidSutra is an independent private information service and not a government entity.
- Data is sourced from identified portals and permitted feeds; official tender documents prevail.
- AI extractions and eligibility assessments are indicative and require independent human verification.
- BidSutra does not guarantee tender awards and does not submit bids.
