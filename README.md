# BidSutra

**Every opportunity. Understood. Before the deadline.**

AI-powered Tender Intelligence & Bid Readiness platform for Indian businesses pursuing government contracts — built as a modular-monolith SaaS starting with IT & Consultancy tenders across Maharashtra and Central Government (CPPP).

> **Important disclaimer:** BidSutra is an independent private information service and is **not** a government portal. Tender records originate from identified portals and permitted sources. The official tender document always prevails over extracted summaries. Eligibility assessments are indicative only; businesses must independently verify eligibility before bidding. BidSutra does not guarantee awards or submit bids on behalf of customers.

## Locked v1 Launch Configuration

These defaults reflect the recommended blueprint configuration and can be adjusted during Milestone 1 review:

| Setting | v1 Decision |
|---|---|
| First customer segment | **IT & Software + Consultancy (PMU, PMC, DPR)** |
| Initial data coverage | **Maharashtra eTender + Central Government (CPPP)** |
| Product language | **English first** (schema supports i18n for Hindi/Marathi later) |
| Architecture | Modular monolith (`Next.js` + `FastAPI` + `Supabase PostgreSQL/Auth/Storage` + `pgvector`) |
| Budget ceiling | ₹10,000 initial spend |
| Repository | `HiteshSangwan0567/New_Programs` |

## Milestone Status

- **Milestone 1 (Complete):**
  - Complete 11-document technical specification package (`docs/01` through `docs/11`).
  - AI structured extraction JSON Schema (`Draft 2020-12`), requirement taxonomy, prompts, and gold-standard evaluation kit.
  - Fail-closed source connector interface + stubs (`connectors/cppp/`, `connectors/maharashtra/`).
- **Milestone 2 (Complete — awaiting review):**
  - PostgreSQL 16 + `pgvector` schema (`0001`), RLS policies (`0002`), and seeds verified against Docker `pgvector/pgvector:pg16`, plus cross-tenant RLS test suite ([database/tests/test_rls_isolation.sql](database/tests/test_rls_isolation.sql)) and [docker-compose.yml](docker-compose.yml).
  - FastAPI SaaS foundation (`apps/api/`) implementing Auth profile bootstrap, Organisations & RBAC membership, Company Profiles/Experience/Certifications/Private Vault contracts, phrase/exclusion Tender Discovery, Eligibility Matching + audited overrides, Saved Tenders + auto-generated checklists, Calendar, and Billing Plans.
  - Responsive Next.js 15 + TypeScript + Vanilla CSS web application (`apps/web/`) with light/dark schemes, native popover nav, container-query responsive tables, and transparent `[DEMO]` / connector-status disclosures.
  - Note: FastAPI currently runs on a thread-safe in-memory store (`storage_mode: "in_memory_demo"`) until live Supabase PostgreSQL/Storage credentials are connected.
- **Milestone 3 (Complete):**
  - Canonical normalisation & conservative 4-tier deduplication engine ([dedup.py](apps/api/services/dedup.py)) — title similarity never auto-merges.
  - Deterministic 0–100 data quality scorer ([data_quality.py](apps/api/services/data_quality.py)) capping missing-deadline records at `65` (never `verified`).
  - Idempotent ingestion worker pipeline ([pipeline.py](workers/ingestion/pipeline.py)), contract-test / manual-export adapter ([fixture_adapter.py](connectors/common/fixture_adapter.py)), and safe CLI importer ([import_permitted_json.py](scripts/import_permitted_json.py)).
  - All 5 platform-admin QA routes ([admin.py](apps/api/routers/admin.py)) + auth-gated `GET /api/v1/tenders/{id}/documents`; updated `/admin` page in `apps/web/`.
- **Milestone 4 (Complete — AI extraction core & eval kit):**
  - Multi-stage extraction worker ([workers/extraction/pipeline.py](workers/extraction/pipeline.py)): doc classifier, INR `Lakh`/`Crore` parser, SHA-256 caching, INR budget breaker, OCR confidence cap (`0.85`), conflict detector, and honest unconfigured LLM boundary.
  - Gold-standard eval harness ([ai/evaluation/harness.py](ai/evaluation/harness.py)) measuring all 7 launch quality gates.
  - Quota-metered `POST /api/v1/tenders/{id}/analyse` & `GET /api/v1/tenders/{id}/extraction` ([analysis.py](apps/api/routers/analysis.py)).
- **Milestone 5 (Complete — amendments, digest & billing webhooks):**
  - Corrigendum diff worker & idempotent subscriber alerts ([workers/amendments/diff.py](workers/amendments/diff.py)).
  - HTML-escaped daily morning digest builder & Resend boundary ([workers/notifications/digest.py](workers/notifications/digest.py)).
  - Notification inbox/preferences routes ([notifications.py](apps/api/routers/notifications.py)), server-priced Razorpay checkout & constant-time HMAC-SHA256 idempotent webhooks ([billing.py](apps/api/routers/billing.py)).
- **Milestone 6 (Complete — CI, container, web trust pages & 48/48 API parity):**
  - GitHub Actions CI ([.github/workflows/ci.yml](.github/workflows/ci.yml)) covering specs, lint, pytest, Postgres 16 RLS tests, and Next.js build (green on `82bfdf2`).
  - Non-root API container ([apps/api/Dockerfile](apps/api/Dockerfile)); `/security` and `/about` pages in `apps/web/`.
  - **48 / 48** API operations from [07_API_SPECIFICATION.md](docs/07_API_SPECIFICATION.md) registered and verified in OpenAPI.
- **Milestone 7 (Complete — live `psycopg` v3 PostgreSQL adapter & full-stack Docker):**
  - Parameterized [postgres_store.py](apps/api/services/postgres_store.py) implementing real `tsvector` Full-Text Search, tenant-scoped company profiles/snapshots, transactional checklist creation, and DB-level idempotent webhook inserts.
  - Live integration test suite ([test_postgres_integration.py](apps/api/tests/test_postgres_integration.py)) wired into GitHub Actions CI against `pgvector/pgvector:pg16` (green on `c045969`).
  - Standalone multi-stage [apps/web/Dockerfile](apps/web/Dockerfile) and full-stack [docker-compose.yml](docker-compose.yml) (`--profile full`).
- **Milestone 8 (Complete — live FastAPI → PostgreSQL routing & HTTP E2E):**
  - Setting `DATABASE_URL` automatically switches core auth, discovery, matching, saved tenders, billing, and tenant-context routes to `postgres_live` mode.
  - Verified end-to-end against live `uvicorn` + Docker `pgvector/pgvector:pg16`.
- **Milestone 9 (Complete — 48/48 Postgres-wired routes, production guard & full live E2E):**
  - Added [postgres_ops.py](apps/api/services/postgres_ops.py) (`PostgresOpsMixin`) and completed PostgreSQL wiring across all remaining API routes: organisations & members, company updates/experience/certifications/document metadata, tender docs/events/saved searches, AI extraction & usage metering, matches/assessments/evidence overrides, saved-tender/checklist updates, calendar, subscription usage, notifications inbox/read/preferences, billing checkout plan lookup, and admin source/run/dedup QA routes.
  - Persisted `eligibility_evidence` rows in [postgres_store.py](apps/api/services/postgres_store.py) and added full SQL discovery filters (`exclude`, `procurement_type`, `source_code`, `ref_no`, `min_value`, `max_value`, `tender_status`, `sort`).
  - Added fail-closed `APP_ENV=production` guard in [main.py](apps/api/main.py) refusing startup without `DATABASE_URL`.
  - Fixed GitHub Actions CI `python-and-specs` dependency install in [.github/workflows/ci.yml](.github/workflows/ci.yml) to install `apps/api/requirements.txt` (including `psycopg`).
  - Verified: `make check` (`38 passed, 1 skipped`), `test_postgres_integration.py` (`1 passed`), and full live `uvicorn` + Postgres 16 HTTP E2E across all domains including cross-tenant `404`, non-admin `403`, webhook HMAC + replay idempotency, and honest `501` unconfigured storage/Razorpay guards.
- **Milestone 10 (Complete — ops CLI, production preflight, legal drafts & public trust pages):**
  - Added unified background worker CLI ([workers/cli.py](workers/cli.py)) supporting `eval-gold`, `diff-snapshots`, and `preview-digest`, plus manual workflow template ([scheduled-jobs.yml](.github/workflows/scheduled-jobs.yml)).
  - Added fail-closed production environment validator ([scripts/preflight_check.py](scripts/preflight_check.py)) checking `APP_ENV`, `DATABASE_URL`, JWT secret strength, disabled demo data, explicit `CORS_ORIGINS`, and `PORTAL_TERMS_REVIEWED` gating.
  - Added counsel-review draft legal pack under `docs/legal/` ([PRIVACY_POLICY_DRAFT.md](docs/legal/PRIVACY_POLICY_DRAFT.md), [TERMS_OF_SERVICE_DRAFT.md](docs/legal/TERMS_OF_SERVICE_DRAFT.md), [DATA_RETENTION_AND_BREACH_POLICY.md](docs/legal/DATA_RETENTION_AND_BREACH_POLICY.md)).
  - Added `/privacy`, `/terms`, and `/help` pages in `apps/web/` linked from the site footer.
  - Added unit tests ([test_milestone10_ops.py](apps/api/tests/test_milestone10_ops.py)): `make check` now reports **41 passed, 1 skipped**.
- **External Go-Live Prerequisites (outside repo):**
  - Legal/ToS verification before enabling CPPP & Maharashtra eTender connectors (`docs/04_DATA_SOURCE_REGISTER.md`).
  - Provisioning Supabase Auth JWKS/SSR + private Storage buckets, `LLM_API_KEY`, `RESEND_API_KEY`, and `RAZORPAY_*` secrets.
  - Curating 100 permitted gold-standard PDFs and completing Privacy Policy / Terms / DPDP legal review (and employment/IP separation review) before accepting payments.

## Repository Layout

```text
.
├── apps/
│   ├── web/            # Next.js frontend scaffold (Milestone 2)
│   └── api/            # FastAPI backend skeleton, schemas, auth contract, eligibility engine, tests
├── workers/            # Background job modules (ingestion, extraction, matching, amendments, notifications)
├── connectors/         # Source-independent procurement portal adapters (common, cppp, maharashtra, gem)
├── database/           # Consolidated schema.sql, numbered migrations, plans/sources seed, demo-only seed
├── ai/                 # Extraction JSON Schema, sample demo JSON, taxonomy, prompts, eval rubric
├── docs/               # 11-document technical specification package
├── scripts/            # Spec & consistency validation utilities
├── .env.example        # Environment variable template (never commit real secrets)
└── Makefile            # Common lint, validation, and test commands
```

## Documentation Index

| Document | Purpose |
|---|---|
| [01_PRODUCT_REQUIREMENTS.md](docs/01_PRODUCT_REQUIREMENTS.md) | Detailed PRD, personas, screens, user journeys, MVP scope & non-goals |
| [02_SYSTEM_ARCHITECTURE.md](docs/02_SYSTEM_ARCHITECTURE.md) | Modular monolith design, component diagram, data flow & global readiness |
| [03_DATABASE_SCHEMA.md](docs/03_DATABASE_SCHEMA.md) | ERD, full table dictionary, indexes, dedup & RLS isolation model |
| [04_DATA_SOURCE_REGISTER.md](docs/04_DATA_SOURCE_REGISTER.md) | Permitted source register, compliance policy, refresh & data quality score |
| [05_AI_EXTRACTION_SPEC.md](docs/05_AI_EXTRACTION_SPEC.md) | Multi-stage extraction pipeline, non-inference rules, conflicts & eval targets |
| [06_ELIGIBILITY_ENGINE.md](docs/06_ELIGIBILITY_ENGINE.md) | Hybrid rules + semantic scoring model, hard pass/fail gates & IT/Consultancy rules |
| [07_API_SPECIFICATION.md](docs/07_API_SPECIFICATION.md) | 48 typed REST endpoints across customer, billing, webhook & admin domains |
| [08_SECURITY_REQUIREMENTS.md](docs/08_SECURITY_REQUIREMENTS.md) | Tenant isolation, storage security, DPDP 2023/Rules 2025, IP separation |
| [09_TESTING_STRATEGY.md](docs/09_TESTING_STRATEGY.md) | Unit, integration, RLS isolation, AI gold-standard & CI quality gates |
| [10_DEPLOYMENT_GUIDE.md](docs/10_DEPLOYMENT_GUIDE.md) | ₹10,000 budget deployment plan, env vars, monitoring, backups & rollback |
| [11_PRODUCT_ROADMAP.md](docs/11_PRODUCT_ROADMAP.md) | 180-day plan, 15-step Antigravity build sequence, GTM, pricing & global path |

## Quick Verification (Local)

```bash
make validate   # Validate JSON schemas, taxonomy, doc/endpoint counts, SQL snapshot sync
make test       # Run pytest suite for auth contract, extraction models, eligibility engine & API health
make lint       # Run ruff checks on Python code
```

To run the API skeleton locally once dependencies are installed:

```bash
uvicorn apps.api.main:app --reload --port 8000
```

## Non-Production / Demo Data Policy

- `database/seed/001_seed_plans_and_sources.sql` contains only plans, requirement taxonomy codes, and source registry metadata.
- `database/seed/002_dev_demo_data.sql` and `ai/extraction/sample_extraction_demo.json` contain **illustrative development data only** (`is_demo = true`). Never load demo seed data into production.
- Connectors in `connectors/cppp/` and `connectors/maharashtra/` are honest interface stubs — they raise `SourceAccessPendingError` until the source's legal terms and permitted retrieval method are verified and signed off in [04_DATA_SOURCE_REGISTER.md](docs/04_DATA_SOURCE_REGISTER.md).