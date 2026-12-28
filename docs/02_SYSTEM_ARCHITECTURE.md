# 02 — System Architecture

## 1. Architectural Style

BidSutra uses a **modular monolith** optimized for a solo founder, ₹10,000 initial budget, and clean future extraction into services once real load justifies it.

- **Single deployable API** (`apps/api/`, FastAPI) organized into isolated domain modules (`auth`, `companies`, `tenders`, `extraction`, `eligibility`, `amendments`, `billing`, `notifications`, `admin`).
- **Single web application** (`apps/web/`, Next.js + TypeScript + Tailwind + shadcn/ui) serving both customer routes and role-gated `/admin` routes.
- **Managed PostgreSQL + Auth + Storage** via Supabase, with **Row-Level Security (RLS)** enforcing tenant isolation at the database layer.
- **Search & vectors** inside PostgreSQL: PostgreSQL Full-Text Search (`tsvector` + GIN) for keyword/exact/exclusion queries and `pgvector` for semantic similarity (no separate Elasticsearch/Pinecone bill at launch).
- **Asynchronous processing** via Python worker modules (`workers/`) triggered by cron / managed scheduler backed by a PostgreSQL `job_queue` table. **No Redis or Kafka** until throughput demands it.

## 2. System Component Diagram

```mermaid
flowchart TB
    subgraph Clients["Clients"]
        Web["Next.js Web App (Customer + Admin)"]
        Email["Email Clients (Daily Digest)"]
    end

    subgraph External["External Services"]
        Sources["Official Portals (CPPP, Maharashtra eTender)"]
        LLM["LLM Provider API (Abstracted)"]
        Resend["Resend (Transactional Email)"]
        Razorpay["Razorpay (Payments & Webhooks)"]
        Sentry["Sentry (Errors & Traces)"]
    end

    subgraph Core["BidSutra Modular Monolith"]
        API["FastAPI API Layer (Auth, RLS Context, Entitlements, Business Rules)"]
        Workers["Python Workers (Ingestion, Extraction, Matching, Amendments, Digest)"]
        Connectors["Source Connectors (cppp, maharashtra, common)"]
        Engine["AI Extraction + Deterministic Eligibility Engine"]
    end

    subgraph Data["Supabase Platform"]
        Auth["Supabase Auth (JWT)"]
        PG["PostgreSQL + FTS + pgvector + RLS"]
        Storage["Private Storage Buckets (Signed URLs)"]
    end

    Web -->|HTTPS + JWT| API
    Web -->|Auth flow| Auth
    API -->|Verify JWT| Auth
    API --> PG
    API --> Storage
    API --> Engine
    API --> Razorpay
    Razorpay -->|Signed Webhook| API
    Connectors -->|Permitted retrieval| Sources
    Workers --> Connectors
    Workers --> Engine
    Workers --> PG
    Workers --> Storage
    Engine --> LLM
    Workers --> Resend
    Resend --> Email
    API -.-> Sentry
    Workers -.-> Sentry
```

## 3. Data Pipeline Architecture

1. **Source adapters (`connectors/`)**: Each portal has an isolated adapter conforming to `SourceConnector`. Disabled unless verified in `docs/04_DATA_SOURCE_REGISTER.md`.
2. **Raw ingestion layer**: Stores raw source metadata, URL, reference number, retrieval timestamp, and SHA-256 content hash in `ingestion_runs` and `tender_sources` (append-only provenance).
3. **Normalisation & deduplication**: Maps heterogeneous portal fields into canonical `tenders` rows using a deterministic candidate key (`normalised_ref_no` + `buyer_org` + `publication_year` + document fingerprint). Never merges blindly on title similarity; keeps `canonical_groups` with confidence score and manual admin review queue.
4. **Document intelligence (`workers/extraction/`)**: Permitted PDFs stored privately → classified (`NIT`, `RFP`, `BOQ`, `CORRIGENDUM`, `ANNEXURE`, `ELIGIBILITY`, `OTHER`) → text & table extraction (`PyMuPDF`, fallback `Tesseract` OCR) with page offsets → provider-abstracted LLM structured JSON extraction → deterministic validation (dates, INR values, conflicts, missing fields).
5. **Eligibility matching (`apps/api/services/eligibility_engine.py`)**: Hybrid evaluation comparing structured `tender_requirements` with verified `company_profiles`, `company_experience`, and `company_certifications`.
6. **Change intelligence & alerts (`workers/amendments/`, `workers/notifications/`)**: Re-checks saved and closing-soon tenders per permitted cadence, creates immutable `tender_events` (`old_value`, `new_value`, `changed_clause`), and sends idempotent Resend email digests.

## 4. Technology Stack Matrix

| Layer | Technology | Rationale |
|---|---|---|
| Frontend | Next.js (App Router), TypeScript, Tailwind CSS, shadcn/ui | Fast UI iteration, SEO landing pages, strong typing |
| Backend API | Python 3.12, FastAPI, Pydantic v2 | Shares runtime with PyMuPDF/OCR/AI pipeline |
| Database | Supabase PostgreSQL 15+ | Managed Postgres, backups, FTS, `pgvector`, RLS |
| Auth | Supabase Auth | Turnkey JWT auth, email verification, password reset |
| File Storage | Supabase Storage (private buckets) | Signed short-lived URLs, org-scoped path policies |
| Search | PostgreSQL `tsvector` + `pgvector` | Zero extra infra cost for v1 |
| PDF / OCR | PyMuPDF (`fitz`) + Tesseract | Local, open-source, deterministic page numbering |
| AI | Provider-abstracted LLM adapter | Avoids vendor lock-in; swap models by cost/accuracy |
| Payments | Razorpay Subscriptions + Webhooks | Standard INR recurring billing + UPI/cards/netbanking |
| Email | Resend | Generous free tier, simple REST API, high deliverability |
| Observability | Structured JSON logs + Sentry | Low-cost error tracking with request/job correlation IDs |

## 5. Multi-Tenancy & Isolation Boundaries

- Every customer-owned record includes `organisation_id`.
- API verifies Supabase JWT → resolves `user_id` and active `organisation_id` membership + role (`owner`, `admin`, `member`, `viewer`) → executes queries under RLS context (or explicit scoped checks where service role is required for background workers).
- Platform-wide reference tables (`tenders`, `tender_sources`, `tender_documents`, `tender_requirements`, `tender_events`, `plans`) are readable by authenticated users (and restricted public fields for `tenders`), writable **only** by `service_role` / `platform_admin`.

## 6. Global Expansion Readiness (Without Premature Complexity)

Without building international connectors in v1, the core schema avoids India-only assumptions:
- Monetary fields always store explicit `currency_code` (ISO 4217, default `'INR'`) alongside numeric minor/major value (see `03_DATABASE_SCHEMA.md`).
- Jurisdiction fields store `country_code` (ISO 3166-1 alpha-2, default `'IN'`), `region_code` (e.g., `'IN-MH'`), and `timezone` (IANA, default `'Asia/Kolkata'`).
- Source identifiers are namespaced by `source_id` rather than assuming CPPP formats.
- Text fields retain `language_code` (BCP 47, default `'en'`) so Hindi/Marathi/EU translations can be added via sidecar translation tables later.
- Procurement classification supports extensible scheme tags (`sector_code`, `taxonomy_code`, future `CPV`/`UNSPSC`).

## 7. Failure Handling & Idempotency

- **Ingestion**: Idempotent upserts keyed by `(source_id, source_tender_id)`. Failed runs record error context in `ingestion_runs` and notify admin.
- **Extraction**: Keyed by `(tender_document_id, extraction_version)` so re-runs never corrupt historical assessments.
- **Webhooks**: Razorpay events stored by unique `provider_event_id` in `billing_webhook_events` before processing.
- **Notifications**: Deduplicated via `(user_id, tender_id, event_type, digest_date)`.
- **External outages**: LLM timeout/budget limit marks extraction `pending_retry` or `unverified` — never fabricates values.
