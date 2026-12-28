# 03 — Database Schema Specification

Authoritative SQL lives in [`database/schema.sql`](../database/schema.sql), composed from versioned migrations [`database/migrations/0001_initial_schema.sql`](../database/migrations/0001_initial_schema.sql) and [`database/migrations/0002_rls_policies.sql`](../database/migrations/0002_rls_policies.sql).

## 1. Conventions & Invariants

- **Primary keys:** UUID (`gen_random_uuid()`) across all domain tables.
- **Timestamps:** `created_at timestamptz NOT NULL DEFAULT now()`, `updated_at timestamptz NOT NULL DEFAULT now()` maintained via trigger `set_updated_at()`.
- **Soft/Demo flagging:** `is_demo boolean NOT NULL DEFAULT false` on tenders, companies, and assessments used in dev seed data so production queries and admins can isolate/exclude demos strictly.
- **Monetary values:** Stored as `numeric(18,2)` plus explicit `currency_code char(3) DEFAULT 'INR'` (never floating point).
- **Internationalization:** `country_code char(2) DEFAULT 'IN'`, `region_code text`, `timezone text DEFAULT 'Asia/Kolkata'`, `language_code text DEFAULT 'en'`.
- **Provenance:** Every sourced record references `data_sources(id)` and preserves `raw_payload jsonb` / original wording.
- **Tenant isolation:** Every tenant table carries `organisation_id` with PostgreSQL Row-Level Security (RLS) enabled.

## 2. Entity-Relationship Diagram

```mermaid
erDiagram
    users ||--o{ organisation_members : belongs_to
    organisations ||--o{ organisation_members : has
    organisations ||--o{ company_profiles : owns
    company_profiles ||--o{ company_experience : records
    company_profiles ||--o{ company_certifications : holds
    company_profiles ||--o{ company_documents : stores

    buyers ||--o{ tenders : issues
    data_sources ||--o{ ingestion_runs : logs
    data_sources ||--o{ tender_sources : supplies
    canonical_tender_groups ||--o{ tenders : groups
    tenders ||--o{ tender_sources : sourced_from
    tenders ||--o{ tender_documents : attaches
    tenders ||--o{ tender_requirements : extracts
    tenders ||--o{ tender_events : tracks
    tender_documents ||--o{ tender_extractions : analyzed_by

    company_profiles ||--o{ eligibility_assessments : evaluated_in
    tenders ||--o{ eligibility_assessments : assessed_for
    eligibility_assessments ||--o{ eligibility_evidence : cites
    tender_requirements ||--o{ eligibility_evidence : checks

    organisations ||--o{ saved_tenders : saves
    tenders ||--o{ saved_tenders : bookmarked_in
    saved_tenders ||--o{ bid_checklist_items : tracks
    organisations ||--o{ saved_searches : saves
    users ||--o{ notifications : receives

    plans ||--o{ subscriptions : defines
    organisations ||--o{ subscriptions : subscribes
    organisations ||--o{ usage_events : meters
    organisations ||--o{ audit_logs : logs
```

## 3. Core Tables Dictionary

### Identity & Tenancy
| Table | Purpose | Key Columns & Constraints |
|---|---|---|
| `users` | Application profile synced with `auth.users` | `id` (PK = `auth.users.id`), `email` (unique), `full_name`, `is_platform_admin`, `preferred_language` |
| `organisations` | Tenant billing & security boundary | `id`, `name`, `gstin`, `pan`, `country_code`, `billing_email`, `status` |
| `organisation_members` | Membership & RBAC | `(organisation_id, user_id)` unique, `role` (`owner`/`admin`/`member`/`viewer`), `invited_by` |

### Company Intelligence (Tenant-Isolated)
| Table | Purpose | Key Columns & Constraints |
|---|---|---|
| `company_profiles` | Structured capability profile (1+ on Team plan) | `organisation_id`, `legal_name`, `primary_sector`, `sectors text[]`, `annual_turnover`, `avg_turnover_3y`, `net_worth`, `employee_count`, `years_experience`, `state_code`, `country_code`, `currency_code`, `profile_embedding vector(1536)` |
| `company_experience` | Past work orders / completed projects | `company_id`, `organisation_id`, `project_name`, `client_name`, `is_government`, `sector`, `contract_value`, `currency_code`, `completion_date`, `document_id`, `verified_status` |
| `company_certifications` | ISO, CMMI, MSME/Udyam, startup, licenses | `company_id`, `organisation_id`, `cert_type`, `cert_number`, `issuer`, `issued_date`, `expiry_date`, `document_id`, `verified_status` |
| `company_documents` | Private vault metadata (actual bytes in private Storage) | `company_id`, `organisation_id`, `doc_category`, `storage_path` (unique), `sha256_hash`, `mime_type`, `size_bytes`, `valid_until`, `uploaded_by` |

### Procurement Data & Provenance (Shared Read, Service-Role Write)
| Table | Purpose | Key Columns & Constraints |
|---|---|---|
| `data_sources` | Live source-access register | `code` (unique: `cppp`, `maharashtra`, `gem`, ...), `name`, `official_url`, `country_code`, `access_method`, `redistribution_status`, `docs_download_allowed`, `refresh_interval_minutes`, `is_enabled`, `terms_reviewed_at` |
| `ingestion_runs` | Connector execution telemetry | `source_id`, `status`, `records_seen`, `records_inserted`, `records_updated`, `error_message`, `started_at`, `finished_at` |
| `buyers` | Normalised government authorities/PSUs | `name`, `normalised_name`, `department_type`, `country_code`, `region_code`, `parent_buyer_id` |
| `canonical_tender_groups` | Cross-portal dedup grouping | `canonical_key` (unique), `confidence`, `match_method`, `needs_admin_review` |
| `tenders` | Core searchable tender entity | `canonical_group_id`, `buyer_id`, `primary_source_id`, `title`, `reference_no`, `normalised_ref_no`, `description`, `sector`, `procurement_type` (`goods`/`works`/`services`), `country_code`, `region_code`, `estimated_value`, `emd_amount`, `tender_fee`, `pbg_percent`, `currency_code`, `published_at`, `pre_bid_at`, `query_deadline_at`, `submission_deadline_at`, `opening_at`, `status` (`active`/`closed`/`cancelled`/`awarded`/`draft`), `quality_score` (0–100), `verification_status`, `last_verified_at`, `is_demo`, `search_vector tsvector`, `embedding vector(1536)` |
| `tender_sources` | Append/upsert provenance per portal | `(source_id, source_tender_id)` unique, `tender_id`, `source_url`, `source_status`, `raw_payload jsonb`, `payload_sha256`, `first_seen_at`, `last_checked_at` |
| `tender_documents` | Versioned tender PDFs/annexures | `tender_id`, `source_id`, `doc_type` (`NIT`/`RFP`/`BOQ`/`CORRIGENDUM`/`ELIGIBILITY`/`ANNEXURE`/`OTHER`), `file_name`, `storage_path`, `source_file_url`, `sha256_hash`, `version_number`, `page_count`, `is_ocr_used`, `is_latest` |
| `tender_extractions` | Versioned structured AI JSON outputs | `tender_id`, `tender_document_id`, `extraction_version`, `provider`, `model`, `payload jsonb`, `missing_fields text[]`, `conflicts jsonb`, `confidence numeric(4,3)`, `validation_status` (`verified`/`needs_review`/`failed`/`unverified`) |
| `requirement_taxonomy` | Standardised 9-category requirement codes | `code` (PK), `category`, `subcategory`, `label`, `default_is_mandatory`, `sector_tags text[]` |
| `tender_requirements` | Normalised extracted clauses with evidence | `tender_id`, `extraction_id`, `document_id`, `taxonomy_code`, `requirement_type`, `title`, `clause_ref`, `source_page`, `verbatim_text`, `operator`, `expected_numeric`, `expected_unit`, `expected_text`, `period_years`, `is_mandatory`, `confidence`, `needs_review` |
| `tender_events` | Corrigendum / amendment / deadline audit log | `tender_id`, `source_id`, `event_type` (`corrigendum`/`deadline_change`/`emd_change`/`clause_change`/`status_change`/`doc_added`), `field_name`, `old_value jsonb`, `new_value jsonb`, `source_page`, `summary`, `detected_at` |

### Intelligence, Workflow & Operations
| Table | Purpose | Key Columns & Constraints |
|---|---|---|
| `eligibility_assessments` | Evaluation of company vs tender | `(tender_id, company_id, assessment_version)` unique, `organisation_id`, `decision` (`POTENTIAL_MATCH`/`HUMAN_REVIEW_REQUIRED`/`NOT_ELIGIBLE_ON_KNOWN_CRITERIA`/`INSUFFICIENT_DATA`), `weighted_score numeric(5,2)`, `dimension_scores jsonb`, `mandatory_failures_count`, `unknown_count`, `review_count`, `recommendation_text`, `assessed_at` |
| `eligibility_evidence` | Per-requirement trace & human overrides | `assessment_id`, `requirement_id`, `organisation_id`, `status` (`PASS`/`FAIL`/`UNKNOWN`/`REVIEW`/`NOT_APPLICABLE`), `company_evidence_type`, `company_evidence_id`, `rationale`, `human_override_status`, `human_override_note`, `overridden_by` |
| `saved_tenders` | Organisation watchlist & bid stage | `(organisation_id, tender_id)` unique, `company_id`, `stage` (`evaluating`/`go`/`preparing`/`submitted`/`no_go`), `assigned_to`, `notes` |
| `bid_checklist_items` | Actionable compliance/submission tasks | `saved_tender_id`, `organisation_id`, `requirement_id`, `title`, `category`, `status` (`pending`/`in_progress`/`ready`/`missing`/`expired`/`waived`), `linked_document_id`, `assigned_to`, `due_at` |
| `saved_searches` | Filter presets & alert flags | `organisation_id`, `user_id`, `name`, `filters jsonb`, `alert_enabled`, `frequency` |
| `notifications` | User alert queue & delivery record | `organisation_id`, `user_id`, `tender_id`, `event_id`, `channel` (`email`), `type`, `title`, `body`, `status` (`pending`/`sent`/`failed`/`read`), `dedup_key` (unique), `sent_at`, `read_at` |
| `job_queue` | Lightweight Postgres async job queue | `job_type`, `payload jsonb`, `status` (`pending`/`running`/`done`/`failed`), `attempts`, `max_attempts`, `run_after`, `last_error`, `idempotency_key` (unique) |
| `plans` | Plan catalog & entitlements | `code` (PK: `free`/`starter`/`professional`/`team`), `monthly_price_inr`, `annual_price_inr`, `entitlements jsonb`, `is_active` |
| `subscriptions` | Org billing lifecycle | `organisation_id`, `plan_id`, `billing_cycle` (`monthly`/`annual`), `status` (`trialing`/`active`/`past_due`/`cancelled`/`expired`), `is_founding_member`, `razorpay_subscription_id`, `current_period_start`, `current_period_end` |
| `billing_webhook_events` | Idempotent Razorpay webhook store | `provider`, `provider_event_id` (unique), `event_type`, `signature_verified`, `payload jsonb`, `processed_at`, `error_message` |
| `usage_events` | Metering for AI analyses, alerts, seats | `organisation_id`, `event_type`, `quantity`, `reference_id`, `metadata jsonb`, `occurred_at` |
| `audit_logs` | Security, auth, override, deletion log | `organisation_id`, `actor_user_id`, `action`, `resource_type`, `resource_id`, `metadata jsonb`, `ip_hash`, `created_at` |

## 4. Indexing Strategy

- **Search:** GIN index on `tenders.search_vector` (weighted `A`: title + reference_no, `B`: buyer/sector, `C`: description); IVFFlat or HNSW index on `tenders.embedding` (added once row count > 1,000; exact scan is faster and cleaner for small datasets).
- **Filtering:** B-tree composite indexes on `(status, submission_deadline_at)`, `(region_code, sector, status)`, `(buyer_id, published_at DESC)`, `(estimated_value)`.
- **Deduplication:** B-tree index on `tenders(normalised_ref_no, buyer_id)` and unique `(source_id, source_tender_id)` on `tender_sources`.
- **Tenancy:** Leading `organisation_id` index on every tenant table to keep RLS checks index-friendly.

## 5. Row-Level Security (RLS) Summary

- Helper SQL function `public.is_org_member(org_id uuid)` and `public.is_org_admin(org_id uuid)` check `organisation_members` against `auth.uid()`.
- Tenant tables enforce `SELECT/INSERT/UPDATE/DELETE` via `is_org_member(organisation_id)` (admin/owner required for membership/billing mutations and deletions).
- `tenders` allows `SELECT` on active non-draft rows for authenticated users (and restricted fields for public discovery via API). Writes require `service_role`.
- `billing_webhook_events`, `job_queue`, `ingestion_runs` are **denied** to `anon`/`authenticated` roles; accessible only via `service_role`.
