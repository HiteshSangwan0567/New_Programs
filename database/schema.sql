-- Consolidated BidSutra Schema Snapshot (0001_initial_schema.sql + 0002_rls_policies.sql)

-- Generated snapshot: keep in sync with database/migrations/.

-- BidSutra Migration 0001: Initial Relational Schema (PostgreSQL 15+ / Supabase)
-- Global-ready (currency_code, country_code, region_code, timezone, language_code).
-- Note: psql is not installed in the Milestone 1 sandbox; verify execution on Supabase/Postgres in Milestone 2.

CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS vector;

-- ── Utility triggers ──────────────────────────────────────────────────────────

CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$;

-- ── Identity & Multi-Tenant Core ──────────────────────────────────────────────

CREATE TABLE public.users (
    id                  uuid PRIMARY KEY, -- Matches auth.users.id on Supabase
    email               text NOT NULL UNIQUE,
    full_name           text,
    phone               text,
    preferred_language  text NOT NULL DEFAULT 'en',
    timezone            text NOT NULL DEFAULT 'Asia/Kolkata',
    is_platform_admin   boolean NOT NULL DEFAULT false,
    notification_prefs  jsonb NOT NULL DEFAULT '{"daily_digest": true, "amendments": true, "deadline_days": [7, 3, 1]}'::jsonb,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE public.organisations (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name                text NOT NULL,
    gstin               text,
    pan                 text,
    country_code        char(2) NOT NULL DEFAULT 'IN',
    state_code          text,
    billing_email       text,
    status              text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'suspended', 'deleted')),
    is_demo             boolean NOT NULL DEFAULT false,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE public.organisation_members (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id     uuid NOT NULL REFERENCES public.organisations(id) ON DELETE CASCADE,
    user_id             uuid NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    role                text NOT NULL CHECK (role IN ('owner', 'admin', 'member', 'viewer')),
    invited_by          uuid REFERENCES public.users(id) ON DELETE SET NULL,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    UNIQUE (organisation_id, user_id)
);

CREATE INDEX idx_org_members_user ON public.organisation_members(user_id);
CREATE INDEX idx_org_members_org ON public.organisation_members(organisation_id);

-- ── Company Intelligence & Private Document Vault ─────────────────────────────

CREATE TABLE public.company_profiles (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id     uuid NOT NULL REFERENCES public.organisations(id) ON DELETE CASCADE,
    legal_name          text NOT NULL,
    primary_sector      text NOT NULL,
    sectors             text[] NOT NULL DEFAULT '{}',
    country_code        char(2) NOT NULL DEFAULT 'IN',
    state_code          text,
    registered_city     text,
    currency_code       char(3) NOT NULL DEFAULT 'INR',
    annual_turnover     numeric(18,2) CHECK (annual_turnover IS NULL OR annual_turnover >= 0),
    avg_turnover_3y     numeric(18,2) CHECK (avg_turnover_3y IS NULL OR avg_turnover_3y >= 0),
    consultancy_turnover numeric(18,2) CHECK (consultancy_turnover IS NULL OR consultancy_turnover >= 0),
    net_worth           numeric(18,2),
    years_experience    numeric(5,2) CHECK (years_experience IS NULL OR years_experience >= 0),
    employee_count      integer CHECK (employee_count IS NULL OR employee_count >= 0),
    govt_project_count  integer NOT NULL DEFAULT 0 CHECK (govt_project_count >= 0),
    is_msme             boolean,
    is_dpiit_startup    boolean,
    is_blacklisted      boolean DEFAULT false,
    has_gst             boolean,
    has_pan             boolean,
    branch_states       text[] NOT NULL DEFAULT '{}',
    capability_summary  text,
    profile_embedding   vector(1536),
    is_demo             boolean NOT NULL DEFAULT false,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_company_profiles_org ON public.company_profiles(organisation_id);

CREATE TABLE public.company_documents (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id     uuid NOT NULL REFERENCES public.organisations(id) ON DELETE CASCADE,
    company_id          uuid NOT NULL REFERENCES public.company_profiles(id) ON DELETE CASCADE,
    doc_category        text NOT NULL CHECK (doc_category IN (
        'incorporation', 'gst', 'pan', 'financial_statement', 'work_order',
        'completion_certificate', 'certification', 'epf_esic', 'msme_udyam',
        'startup_dpiit', 'statutory_declaration', 'other'
    )),
    title               text NOT NULL,
    storage_path        text NOT NULL UNIQUE,
    sha256_hash         text,
    mime_type           text NOT NULL,
    size_bytes          bigint NOT NULL CHECK (size_bytes > 0 AND size_bytes <= 52428800),
    valid_from          date,
    valid_until         date,
    uploaded_by         uuid REFERENCES public.users(id) ON DELETE SET NULL,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_company_documents_org ON public.company_documents(organisation_id, company_id);
CREATE INDEX idx_company_documents_expiry ON public.company_documents(valid_until) WHERE valid_until IS NOT NULL;

CREATE TABLE public.company_experience (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id     uuid NOT NULL REFERENCES public.organisations(id) ON DELETE CASCADE,
    company_id          uuid NOT NULL REFERENCES public.company_profiles(id) ON DELETE CASCADE,
    project_name        text NOT NULL,
    client_name         text NOT NULL,
    is_government       boolean NOT NULL DEFAULT false,
    sector              text NOT NULL,
    sub_sector_tags     text[] NOT NULL DEFAULT '{}',
    currency_code       char(3) NOT NULL DEFAULT 'INR',
    contract_value      numeric(18,2) CHECK (contract_value IS NULL OR contract_value >= 0),
    start_date          date,
    completion_date     date,
    status              text NOT NULL DEFAULT 'completed' CHECK (status IN ('ongoing', 'completed', 'terminated')),
    document_id         uuid REFERENCES public.company_documents(id) ON DELETE SET NULL,
    verified_status     text NOT NULL DEFAULT 'self_declared' CHECK (verified_status IN ('self_declared', 'document_attached', 'verified')),
    description         text,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_company_experience_org ON public.company_experience(organisation_id, company_id);

CREATE TABLE public.company_certifications (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id     uuid NOT NULL REFERENCES public.organisations(id) ON DELETE CASCADE,
    company_id          uuid NOT NULL REFERENCES public.company_profiles(id) ON DELETE CASCADE,
    cert_type           text NOT NULL, -- e.g., ISO_9001, ISO_27001, CMMI_L3, CERT_IN, MSME
    cert_number         text,
    issuer              text,
    issued_date         date,
    expiry_date         date,
    document_id         uuid REFERENCES public.company_documents(id) ON DELETE SET NULL,
    verified_status     text NOT NULL DEFAULT 'self_declared' CHECK (verified_status IN ('self_declared', 'document_attached', 'verified')),
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_company_certs_org ON public.company_certifications(organisation_id, company_id);
CREATE INDEX idx_company_certs_expiry ON public.company_certifications(expiry_date) WHERE expiry_date IS NOT NULL;

-- ── Procurement Sources, Buyers & Canonical Tenders ───────────────────────────

CREATE TABLE public.data_sources (
    id                       uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    code                     text NOT NULL UNIQUE,
    name                     text NOT NULL,
    official_url             text NOT NULL,
    country_code             char(2) NOT NULL DEFAULT 'IN',
    region_code              text,
    access_method            text NOT NULL,
    terms_notes              text,
    auth_required            boolean NOT NULL DEFAULT false,
    redistribution_status    text NOT NULL DEFAULT 'unknown' CHECK (redistribution_status IN ('allowed', 'restricted', 'licensed', 'unknown')),
    docs_download_allowed    boolean NOT NULL DEFAULT false,
    refresh_interval_minutes integer NOT NULL DEFAULT 1440 CHECK (refresh_interval_minutes >= 15),
    compliance_status        text NOT NULL DEFAULT 'pending_review' CHECK (compliance_status IN ('approved', 'pending_review', 'restricted', 'planned')),
    is_enabled               boolean NOT NULL DEFAULT false,
    terms_reviewed_at        timestamptz,
    created_at               timestamptz NOT NULL DEFAULT now(),
    updated_at               timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE public.ingestion_runs (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    source_id           uuid NOT NULL REFERENCES public.data_sources(id) ON DELETE RESTRICT,
    status              text NOT NULL CHECK (status IN ('queued', 'running', 'succeeded', 'failed', 'skipped_disabled')),
    records_seen        integer NOT NULL DEFAULT 0,
    records_inserted    integer NOT NULL DEFAULT 0,
    records_updated     integer NOT NULL DEFAULT 0,
    error_message       text,
    metadata            jsonb NOT NULL DEFAULT '{}'::jsonb,
    started_at          timestamptz NOT NULL DEFAULT now(),
    finished_at         timestamptz,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_ingestion_runs_source ON public.ingestion_runs(source_id, started_at DESC);

CREATE TABLE public.buyers (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name                text NOT NULL,
    normalised_name     text NOT NULL,
    department_type     text, -- central_ministry, state_dept, psu, ulb, autonomous
    country_code        char(2) NOT NULL DEFAULT 'IN',
    region_code         text,
    parent_buyer_id     uuid REFERENCES public.buyers(id) ON DELETE SET NULL,
    official_website    text,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    UNIQUE (normalised_name, country_code, region_code)
);

CREATE TABLE public.canonical_tender_groups (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    canonical_key       text NOT NULL UNIQUE,
    confidence          numeric(4,3) NOT NULL CHECK (confidence >= 0 AND confidence <= 1),
    match_method        text NOT NULL, -- doc_sha256, ref_buyer_year, ref_closing, manual
    needs_admin_review  boolean NOT NULL DEFAULT false,
    resolved_by         uuid REFERENCES public.users(id) ON DELETE SET NULL,
    resolved_at         timestamptz,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE public.tenders (
    id                      uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    canonical_group_id      uuid REFERENCES public.canonical_tender_groups(id) ON DELETE SET NULL,
    buyer_id                uuid REFERENCES public.buyers(id) ON DELETE SET NULL,
    primary_source_id       uuid NOT NULL REFERENCES public.data_sources(id) ON DELETE RESTRICT,
    title                   text NOT NULL,
    reference_no            text,
    normalised_ref_no       text,
    description             text,
    sector                  text, -- it_software, consultancy, civil_infra, electrical, supply, other
    sub_sector_tags         text[] NOT NULL DEFAULT '{}',
    classification_code     text, -- extensible (e.g., future CPV / UNSPSC)
    procurement_type        text CHECK (procurement_type IS NULL OR procurement_type IN ('goods', 'works', 'services', 'consultancy')),
    country_code            char(2) NOT NULL DEFAULT 'IN',
    region_code             text, -- e.g., IN-MH, IN-DL, IN-CENTRAL
    timezone                text NOT NULL DEFAULT 'Asia/Kolkata',
    language_code           text NOT NULL DEFAULT 'en',
    currency_code           char(3) NOT NULL DEFAULT 'INR',
    estimated_value         numeric(18,2) CHECK (estimated_value IS NULL OR estimated_value >= 0),
    emd_amount              numeric(18,2) CHECK (emd_amount IS NULL OR emd_amount >= 0),
    tender_fee              numeric(18,2) CHECK (tender_fee IS NULL OR tender_fee >= 0),
    pbg_percent             numeric(5,2) CHECK (pbg_percent IS NULL OR (pbg_percent >= 0 AND pbg_percent <= 100)),
    published_at            timestamptz,
    pre_bid_at              timestamptz,
    query_deadline_at       timestamptz,
    submission_deadline_at  timestamptz,
    opening_at              timestamptz,
    status                  text NOT NULL DEFAULT 'active' CHECK (status IN ('draft', 'active', 'closed', 'cancelled', 'awarded')),
    quality_score           smallint NOT NULL DEFAULT 0 CHECK (quality_score >= 0 AND quality_score <= 100),
    verification_status     text NOT NULL DEFAULT 'partial' CHECK (verification_status IN ('verified', 'partial', 'unverified', 'demo')),
    official_url            text NOT NULL,
    last_verified_at        timestamptz,
    is_demo                 boolean NOT NULL DEFAULT false,
    search_vector           tsvector,
    embedding               vector(1536),
    created_at              timestamptz NOT NULL DEFAULT now(),
    updated_at              timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT chk_verified_requires_deadline CHECK (
        verification_status <> 'verified' OR submission_deadline_at IS NOT NULL
    )
);

CREATE INDEX idx_tenders_status_deadline ON public.tenders(status, submission_deadline_at);
CREATE INDEX idx_tenders_region_sector ON public.tenders(region_code, sector, status);
CREATE INDEX idx_tenders_buyer_published ON public.tenders(buyer_id, published_at DESC);
CREATE INDEX idx_tenders_estimated_value ON public.tenders(estimated_value);
CREATE INDEX idx_tenders_norm_ref ON public.tenders(normalised_ref_no, buyer_id);
CREATE INDEX idx_tenders_search_vector ON public.tenders USING GIN(search_vector);

CREATE OR REPLACE FUNCTION public.update_tender_search_vector()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.search_vector :=
        setweight(to_tsvector('english', coalesce(NEW.title, '')), 'A') ||
        setweight(to_tsvector('english', coalesce(NEW.reference_no, '')), 'A') ||
        setweight(to_tsvector('english', coalesce(NEW.sector, '')), 'B') ||
        setweight(to_tsvector('english', coalesce(NEW.region_code, '')), 'B') ||
        setweight(to_tsvector('english', coalesce(NEW.description, '')), 'C');
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_tenders_search_vector
BEFORE INSERT OR UPDATE OF title, reference_no, sector, region_code, description
ON public.tenders
FOR EACH ROW EXECUTE FUNCTION public.update_tender_search_vector();

CREATE TABLE public.tender_sources (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tender_id           uuid NOT NULL REFERENCES public.tenders(id) ON DELETE CASCADE,
    source_id           uuid NOT NULL REFERENCES public.data_sources(id) ON DELETE RESTRICT,
    source_tender_id    text NOT NULL,
    source_url          text NOT NULL,
    source_status       text,
    raw_payload         jsonb NOT NULL DEFAULT '{}'::jsonb,
    payload_sha256      text NOT NULL,
    first_seen_at       timestamptz NOT NULL DEFAULT now(),
    last_checked_at     timestamptz NOT NULL DEFAULT now(),
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    UNIQUE (source_id, source_tender_id)
);

CREATE INDEX idx_tender_sources_tender ON public.tender_sources(tender_id);

CREATE TABLE public.tender_documents (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tender_id           uuid NOT NULL REFERENCES public.tenders(id) ON DELETE CASCADE,
    source_id           uuid NOT NULL REFERENCES public.data_sources(id) ON DELETE RESTRICT,
    doc_type            text NOT NULL CHECK (doc_type IN ('NIT', 'RFP', 'BOQ', 'CORRIGENDUM', 'ELIGIBILITY', 'ANNEXURE', 'OTHER')),
    file_name           text NOT NULL,
    storage_path        text,
    source_file_url     text,
    mime_type           text,
    size_bytes          bigint CHECK (size_bytes IS NULL OR size_bytes >= 0),
    sha256_hash         text,
    version_number      integer NOT NULL DEFAULT 1 CHECK (version_number >= 1),
    page_count          integer CHECK (page_count IS NULL OR page_count >= 0),
    is_ocr_used         boolean NOT NULL DEFAULT false,
    is_latest           boolean NOT NULL DEFAULT true,
    published_at        timestamptz,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_tender_documents_tender ON public.tender_documents(tender_id, is_latest);

-- ── Requirement Taxonomy, AI Extractions & Amendments ─────────────────────────

CREATE TABLE public.requirement_taxonomy (
    code                  text PRIMARY KEY,
    category              text NOT NULL CHECK (category IN (
        'financial', 'experience', 'legal', 'technical', 'human_resources',
        'geography', 'operational', 'commercial', 'compliance'
    )),
    subcategory           text NOT NULL,
    label                 text NOT NULL,
    default_is_mandatory  boolean NOT NULL DEFAULT true,
    sector_tags           text[] NOT NULL DEFAULT '{}',
    created_at            timestamptz NOT NULL DEFAULT now(),
    updated_at            timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE public.tender_extractions (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tender_id           uuid NOT NULL REFERENCES public.tenders(id) ON DELETE CASCADE,
    tender_document_id  uuid REFERENCES public.tender_documents(id) ON DELETE SET NULL,
    extraction_version  integer NOT NULL DEFAULT 1,
    provider            text NOT NULL,
    model               text NOT NULL,
    prompt_version      text NOT NULL,
    payload             jsonb NOT NULL,
    missing_fields      text[] NOT NULL DEFAULT '{}',
    conflicts           jsonb NOT NULL DEFAULT '[]'::jsonb,
    confidence          numeric(4,3) CHECK (confidence IS NULL OR (confidence >= 0 AND confidence <= 1)),
    validation_status   text NOT NULL DEFAULT 'needs_review' CHECK (validation_status IN ('verified', 'needs_review', 'failed', 'unverified', 'demo')),
    token_usage         jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tender_id, tender_document_id, extraction_version)
);

CREATE TABLE public.tender_requirements (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tender_id           uuid NOT NULL REFERENCES public.tenders(id) ON DELETE CASCADE,
    extraction_id       uuid REFERENCES public.tender_extractions(id) ON DELETE SET NULL,
    document_id         uuid REFERENCES public.tender_documents(id) ON DELETE SET NULL,
    taxonomy_code       text REFERENCES public.requirement_taxonomy(code) ON DELETE RESTRICT,
    requirement_type    text NOT NULL, -- Mirrors taxonomy_code or structured type
    title               text NOT NULL,
    clause_ref          text,
    source_page         integer CHECK (source_page IS NULL OR source_page >= 1),
    verbatim_text       text,
    operator            text CHECK (operator IS NULL OR operator IN ('gte', 'lte', 'eq', 'in', 'exists', 'bool_true', 'bool_false', 'review')),
    expected_numeric    numeric(18,2),
    expected_unit       text, -- INR, years, count, percent
    expected_text       text,
    period_years        smallint,
    metric_type         text, -- annual_each_year, average_annual, cumulative, single_project
    is_mandatory        boolean NOT NULL DEFAULT true,
    confidence          numeric(4,3) CHECK (confidence IS NULL OR (confidence >= 0 AND confidence <= 1)),
    needs_review        boolean NOT NULL DEFAULT false,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_tender_requirements_tender ON public.tender_requirements(tender_id);
CREATE INDEX idx_tender_requirements_taxonomy ON public.tender_requirements(taxonomy_code);

CREATE TABLE public.tender_events (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tender_id           uuid NOT NULL REFERENCES public.tenders(id) ON DELETE CASCADE,
    source_id           uuid NOT NULL REFERENCES public.data_sources(id) ON DELETE RESTRICT,
    event_type          text NOT NULL CHECK (event_type IN (
        'corrigendum', 'deadline_change', 'emd_change', 'fee_change',
        'clause_change', 'status_change', 'doc_added', 'verification_update'
    )),
    field_name          text,
    old_value           jsonb,
    new_value           jsonb,
    previous_doc_id     uuid REFERENCES public.tender_documents(id) ON DELETE SET NULL,
    new_doc_id          uuid REFERENCES public.tender_documents(id) ON DELETE SET NULL,
    source_page         integer CHECK (source_page IS NULL OR source_page >= 1),
    summary             text NOT NULL,
    detected_at         timestamptz NOT NULL DEFAULT now(),
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_tender_events_tender ON public.tender_events(tender_id, detected_at DESC);

-- ── Eligibility Assessments & Bid-Readiness Workspace ─────────────────────────

CREATE TABLE public.eligibility_assessments (
    id                        uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id           uuid NOT NULL REFERENCES public.organisations(id) ON DELETE CASCADE,
    company_id                uuid NOT NULL REFERENCES public.company_profiles(id) ON DELETE CASCADE,
    tender_id                 uuid NOT NULL REFERENCES public.tenders(id) ON DELETE CASCADE,
    assessment_version        integer NOT NULL DEFAULT 1,
    engine_version            text NOT NULL DEFAULT '1.0.0',
    decision                  text NOT NULL CHECK (decision IN (
        'POTENTIAL_MATCH', 'HUMAN_REVIEW_REQUIRED',
        'NOT_ELIGIBLE_ON_KNOWN_CRITERIA', 'INSUFFICIENT_DATA'
    )),
    weighted_score            numeric(5,2) NOT NULL CHECK (weighted_score >= 0 AND weighted_score <= 100),
    coverage_percent          numeric(5,2) NOT NULL CHECK (coverage_percent >= 0 AND coverage_percent <= 100),
    dimension_scores          jsonb NOT NULL DEFAULT '{}'::jsonb,
    mandatory_failures_count  integer NOT NULL DEFAULT 0,
    unknown_count             integer NOT NULL DEFAULT 0,
    review_count              integer NOT NULL DEFAULT 0,
    recommendation_text       text NOT NULL,
    is_demo                   boolean NOT NULL DEFAULT false,
    assessed_at               timestamptz NOT NULL DEFAULT now(),
    created_at                timestamptz NOT NULL DEFAULT now(),
    updated_at                timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tender_id, company_id, assessment_version)
);

CREATE INDEX idx_assessments_org_company ON public.eligibility_assessments(organisation_id, company_id, weighted_score DESC);

CREATE TABLE public.eligibility_evidence (
    id                      uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id         uuid NOT NULL REFERENCES public.organisations(id) ON DELETE CASCADE,
    assessment_id           uuid NOT NULL REFERENCES public.eligibility_assessments(id) ON DELETE CASCADE,
    requirement_id          uuid NOT NULL REFERENCES public.tender_requirements(id) ON DELETE CASCADE,
    status                  text NOT NULL CHECK (status IN ('PASS', 'FAIL', 'UNKNOWN', 'REVIEW', 'NOT_APPLICABLE')),
    company_evidence_type   text,
    company_evidence_id     uuid,
    company_evidence_value  jsonb,
    rationale               text NOT NULL,
    human_override_status   text CHECK (human_override_status IS NULL OR human_override_status IN ('PASS', 'FAIL', 'UNKNOWN', 'REVIEW', 'NOT_APPLICABLE')),
    human_override_note     text,
    overridden_by           uuid REFERENCES public.users(id) ON DELETE SET NULL,
    overridden_at           timestamptz,
    created_at              timestamptz NOT NULL DEFAULT now(),
    updated_at              timestamptz NOT NULL DEFAULT now(),
    UNIQUE (assessment_id, requirement_id)
);

CREATE INDEX idx_eligibility_evidence_org ON public.eligibility_evidence(organisation_id, assessment_id);

CREATE TABLE public.saved_tenders (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id     uuid NOT NULL REFERENCES public.organisations(id) ON DELETE CASCADE,
    company_id          uuid REFERENCES public.company_profiles(id) ON DELETE SET NULL,
    tender_id           uuid NOT NULL REFERENCES public.tenders(id) ON DELETE CASCADE,
    stage               text NOT NULL DEFAULT 'evaluating' CHECK (stage IN ('evaluating', 'go', 'preparing', 'submitted', 'no_go')),
    assigned_to         uuid REFERENCES public.users(id) ON DELETE SET NULL,
    notes               text,
    saved_by            uuid REFERENCES public.users(id) ON DELETE SET NULL,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    UNIQUE (organisation_id, tender_id)
);

CREATE INDEX idx_saved_tenders_org ON public.saved_tenders(organisation_id, stage);

CREATE TABLE public.bid_checklist_items (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id     uuid NOT NULL REFERENCES public.organisations(id) ON DELETE CASCADE,
    saved_tender_id     uuid NOT NULL REFERENCES public.saved_tenders(id) ON DELETE CASCADE,
    requirement_id      uuid REFERENCES public.tender_requirements(id) ON DELETE SET NULL,
    title               text NOT NULL,
    category            text NOT NULL DEFAULT 'compliance',
    status              text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'in_progress', 'ready', 'missing', 'expired', 'waived')),
    linked_document_id  uuid REFERENCES public.company_documents(id) ON DELETE SET NULL,
    assigned_to         uuid REFERENCES public.users(id) ON DELETE SET NULL,
    due_at              timestamptz,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_bid_checklist_org ON public.bid_checklist_items(organisation_id, saved_tender_id);

CREATE TABLE public.saved_searches (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id     uuid NOT NULL REFERENCES public.organisations(id) ON DELETE CASCADE,
    user_id             uuid NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    name                text NOT NULL,
    filters             jsonb NOT NULL DEFAULT '{}'::jsonb,
    alert_enabled       boolean NOT NULL DEFAULT true,
    frequency           text NOT NULL DEFAULT 'daily' CHECK (frequency IN ('daily', 'weekly', 'off')),
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_saved_searches_org ON public.saved_searches(organisation_id);

-- ── Notifications & Lightweight Job Queue ─────────────────────────────────────

CREATE TABLE public.notifications (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id     uuid NOT NULL REFERENCES public.organisations(id) ON DELETE CASCADE,
    user_id             uuid NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    tender_id           uuid REFERENCES public.tenders(id) ON DELETE SET NULL,
    event_id            uuid REFERENCES public.tender_events(id) ON DELETE SET NULL,
    channel             text NOT NULL DEFAULT 'email' CHECK (channel IN ('email', 'in_app')),
    notification_type   text NOT NULL CHECK (notification_type IN ('daily_digest', 'new_match', 'amendment', 'deadline_reminder', 'expiry_warning', 'system')),
    title               text NOT NULL,
    body                text NOT NULL,
    status              text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'sent', 'failed', 'read')),
    dedup_key           text UNIQUE,
    provider_message_id text,
    sent_at             timestamptz,
    read_at             timestamptz,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_notifications_user ON public.notifications(user_id, created_at DESC);

CREATE TABLE public.job_queue (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    job_type            text NOT NULL,
    payload             jsonb NOT NULL DEFAULT '{}'::jsonb,
    status              text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'running', 'done', 'failed')),
    attempts            integer NOT NULL DEFAULT 0,
    max_attempts        integer NOT NULL DEFAULT 3,
    run_after           timestamptz NOT NULL DEFAULT now(),
    locked_at           timestamptz,
    last_error          text,
    idempotency_key     text UNIQUE,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_job_queue_pending ON public.job_queue(status, run_after) WHERE status = 'pending';

-- ── Billing, Entitlements, Usage & Audit Logs ─────────────────────────────────

CREATE TABLE public.plans (
    code                text PRIMARY KEY,
    name                text NOT NULL,
    currency_code       char(3) NOT NULL DEFAULT 'INR',
    monthly_price       numeric(10,2) NOT NULL CHECK (monthly_price >= 0),
    annual_price        numeric(10,2) NOT NULL CHECK (annual_price >= 0),
    entitlements        jsonb NOT NULL DEFAULT '{}'::jsonb,
    is_active           boolean NOT NULL DEFAULT true,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE public.subscriptions (
    id                        uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id           uuid NOT NULL REFERENCES public.organisations(id) ON DELETE CASCADE,
    plan_code                 text NOT NULL REFERENCES public.plans(code) ON DELETE RESTRICT,
    billing_cycle             text NOT NULL DEFAULT 'monthly' CHECK (billing_cycle IN ('monthly', 'annual')),
    status                    text NOT NULL DEFAULT 'active' CHECK (status IN ('trialing', 'active', 'past_due', 'cancelled', 'expired')),
    is_founding_member        boolean NOT NULL DEFAULT false,
    razorpay_customer_id      text,
    razorpay_subscription_id  text UNIQUE,
    current_period_start      timestamptz,
    current_period_end        timestamptz,
    cancelled_at              timestamptz,
    created_at                timestamptz NOT NULL DEFAULT now(),
    updated_at                timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_subscriptions_org ON public.subscriptions(organisation_id, status);

CREATE TABLE public.billing_webhook_events (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    provider            text NOT NULL DEFAULT 'razorpay',
    provider_event_id   text NOT NULL UNIQUE,
    event_type          text NOT NULL,
    signature_verified  boolean NOT NULL DEFAULT false,
    payload             jsonb NOT NULL,
    processed_at        timestamptz,
    error_message       text,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE public.usage_events (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id     uuid NOT NULL REFERENCES public.organisations(id) ON DELETE CASCADE,
    event_type          text NOT NULL, -- ai_analysis, tender_match, email_alert, doc_upload
    quantity            integer NOT NULL DEFAULT 1 CHECK (quantity > 0),
    reference_id        uuid,
    metadata            jsonb NOT NULL DEFAULT '{}'::jsonb,
    occurred_at         timestamptz NOT NULL DEFAULT now(),
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_usage_events_org_time ON public.usage_events(organisation_id, event_type, occurred_at DESC);

CREATE TABLE public.audit_logs (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id     uuid REFERENCES public.organisations(id) ON DELETE SET NULL,
    actor_user_id       uuid REFERENCES public.users(id) ON DELETE SET NULL,
    action              text NOT NULL,
    resource_type       text NOT NULL,
    resource_id         uuid,
    metadata            jsonb NOT NULL DEFAULT '{}'::jsonb,
    ip_hash             text,
    created_at          timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_audit_logs_org_time ON public.audit_logs(organisation_id, created_at DESC);

-- ── Attach updated_at triggers across mutable tables ──────────────────────────

DO $$
DECLARE
    tbl text;
BEGIN
    FOREACH tbl IN ARRAY ARRAY[
        'users', 'organisations', 'organisation_members', 'company_profiles',
        'company_documents', 'company_experience', 'company_certifications',
        'data_sources', 'ingestion_runs', 'buyers', 'canonical_tender_groups',
        'tenders', 'tender_sources', 'tender_documents', 'requirement_taxonomy',
        'tender_extractions', 'tender_requirements', 'tender_events',
        'eligibility_assessments', 'eligibility_evidence', 'saved_tenders',
        'bid_checklist_items', 'saved_searches', 'notifications', 'job_queue',
        'plans', 'subscriptions', 'billing_webhook_events', 'usage_events'
    ]
    LOOP
        EXECUTE format(
            'CREATE TRIGGER trg_%s_updated_at BEFORE UPDATE ON public.%I FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();',
            tbl, tbl
        );
    END LOOP;
END;
$$;


-- BidSutra Migration 0002: Row-Level Security (RLS) Policies
-- Designed for Supabase PostgreSQL where auth.uid() returns the verified JWT subject UUID.
-- Default posture: deny all unless explicitly permitted. service_role bypasses RLS.

-- ── Membership helper functions ───────────────────────────────────────────────

CREATE OR REPLACE FUNCTION public.is_org_member(target_org_id uuid)
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM public.organisation_members m
        WHERE m.organisation_id = target_org_id
          AND m.user_id = auth.uid()
    );
$$;

CREATE OR REPLACE FUNCTION public.has_org_role(target_org_id uuid, allowed_roles text[])
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM public.organisation_members m
        WHERE m.organisation_id = target_org_id
          AND m.user_id = auth.uid()
          AND m.role = ANY(allowed_roles)
    );
$$;

CREATE OR REPLACE FUNCTION public.is_platform_admin()
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM public.users u
        WHERE u.id = auth.uid()
          AND u.is_platform_admin = true
    );
$$;

-- ── Enable RLS on EVERY table ─────────────────────────────────────────────────

ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.organisations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.organisation_members ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.company_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.company_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.company_experience ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.company_certifications ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.data_sources ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.ingestion_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.buyers ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.canonical_tender_groups ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.tenders ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.tender_sources ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.tender_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.requirement_taxonomy ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.tender_extractions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.tender_requirements ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.tender_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.eligibility_assessments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.eligibility_evidence ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.saved_tenders ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.bid_checklist_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.saved_searches ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.notifications ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.job_queue ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.plans ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.subscriptions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.billing_webhook_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.usage_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.audit_logs ENABLE ROW LEVEL SECURITY;

-- ── Identity & Tenancy Policies ───────────────────────────────────────────────

CREATE POLICY users_select_self ON public.users
    FOR SELECT USING (id = auth.uid() OR public.is_platform_admin());
CREATE POLICY users_update_self ON public.users
    FOR UPDATE USING (id = auth.uid())
    WITH CHECK (id = auth.uid() AND is_platform_admin = public.is_platform_admin());

CREATE POLICY orgs_select_member ON public.organisations
    FOR SELECT USING (public.is_org_member(id) OR public.is_platform_admin());
CREATE POLICY orgs_update_admin ON public.organisations
    FOR UPDATE USING (public.has_org_role(id, ARRAY['owner', 'admin']))
    WITH CHECK (public.has_org_role(id, ARRAY['owner', 'admin']));

CREATE POLICY org_members_select_member ON public.organisation_members
    FOR SELECT USING (public.is_org_member(organisation_id) OR public.is_platform_admin());
CREATE POLICY org_members_manage_admin ON public.organisation_members
    FOR ALL USING (public.has_org_role(organisation_id, ARRAY['owner', 'admin']))
    WITH CHECK (public.has_org_role(organisation_id, ARRAY['owner', 'admin']));

-- ── Company Intelligence & Private Vault Policies ─────────────────────────────

CREATE POLICY company_profiles_select ON public.company_profiles
    FOR SELECT USING (public.is_org_member(organisation_id));
CREATE POLICY company_profiles_write ON public.company_profiles
    FOR ALL USING (public.has_org_role(organisation_id, ARRAY['owner', 'admin', 'member']))
    WITH CHECK (public.has_org_role(organisation_id, ARRAY['owner', 'admin', 'member']));

CREATE POLICY company_documents_select ON public.company_documents
    FOR SELECT USING (public.is_org_member(organisation_id));
CREATE POLICY company_documents_write ON public.company_documents
    FOR ALL USING (public.has_org_role(organisation_id, ARRAY['owner', 'admin', 'member']))
    WITH CHECK (public.has_org_role(organisation_id, ARRAY['owner', 'admin', 'member']));

CREATE POLICY company_experience_select ON public.company_experience
    FOR SELECT USING (public.is_org_member(organisation_id));
CREATE POLICY company_experience_write ON public.company_experience
    FOR ALL USING (public.has_org_role(organisation_id, ARRAY['owner', 'admin', 'member']))
    WITH CHECK (public.has_org_role(organisation_id, ARRAY['owner', 'admin', 'member']));

CREATE POLICY company_certs_select ON public.company_certifications
    FOR SELECT USING (public.is_org_member(organisation_id));
CREATE POLICY company_certs_write ON public.company_certifications
    FOR ALL USING (public.has_org_role(organisation_id, ARRAY['owner', 'admin', 'member']))
    WITH CHECK (public.has_org_role(organisation_id, ARRAY['owner', 'admin', 'member']));

-- ── Shared Procurement Reference Data (Read-Only for Customers) ───────────────

CREATE POLICY data_sources_read_all ON public.data_sources
    FOR SELECT USING (true);
CREATE POLICY buyers_read_all ON public.buyers
    FOR SELECT USING (true);
CREATE POLICY requirement_taxonomy_read_all ON public.requirement_taxonomy
    FOR SELECT USING (true);
CREATE POLICY plans_read_active ON public.plans
    FOR SELECT USING (is_active = true OR public.is_platform_admin());

CREATE POLICY tenders_read_non_draft ON public.tenders
    FOR SELECT USING (status <> 'draft' OR public.is_platform_admin());
CREATE POLICY tender_sources_read_auth ON public.tender_sources
    FOR SELECT USING (auth.uid() IS NOT NULL OR public.is_platform_admin());
CREATE POLICY tender_documents_read_auth ON public.tender_documents
    FOR SELECT USING (auth.uid() IS NOT NULL OR public.is_platform_admin());
CREATE POLICY tender_extractions_read_auth ON public.tender_extractions
    FOR SELECT USING (auth.uid() IS NOT NULL OR public.is_platform_admin());
CREATE POLICY tender_requirements_read_auth ON public.tender_requirements
    FOR SELECT USING (auth.uid() IS NOT NULL OR public.is_platform_admin());
CREATE POLICY tender_events_read_auth ON public.tender_events
    FOR SELECT USING (auth.uid() IS NOT NULL OR public.is_platform_admin());

-- Admin-only operational tables (service_role bypasses RLS; clients denied unless platform admin for reads)
CREATE POLICY ingestion_runs_admin_read ON public.ingestion_runs
    FOR SELECT USING (public.is_platform_admin());
CREATE POLICY canonical_groups_admin_read ON public.canonical_tender_groups
    FOR SELECT USING (public.is_platform_admin());
-- job_queue and billing_webhook_events intentionally have NO user/anon policies (service_role only).

-- ── Assessments, Saved Workspace, Notifications & Billing Policies ────────────

CREATE POLICY assessments_select ON public.eligibility_assessments
    FOR SELECT USING (public.is_org_member(organisation_id));
CREATE POLICY assessments_write ON public.eligibility_assessments
    FOR INSERT WITH CHECK (public.has_org_role(organisation_id, ARRAY['owner', 'admin', 'member']));

CREATE POLICY evidence_select ON public.eligibility_evidence
    FOR SELECT USING (public.is_org_member(organisation_id));
CREATE POLICY evidence_override_write ON public.eligibility_evidence
    FOR UPDATE USING (public.has_org_role(organisation_id, ARRAY['owner', 'admin', 'member']))
    WITH CHECK (public.has_org_role(organisation_id, ARRAY['owner', 'admin', 'member']));

CREATE POLICY saved_tenders_select ON public.saved_tenders
    FOR SELECT USING (public.is_org_member(organisation_id));
CREATE POLICY saved_tenders_write ON public.saved_tenders
    FOR ALL USING (public.has_org_role(organisation_id, ARRAY['owner', 'admin', 'member']))
    WITH CHECK (public.has_org_role(organisation_id, ARRAY['owner', 'admin', 'member']));

CREATE POLICY checklist_select ON public.bid_checklist_items
    FOR SELECT USING (public.is_org_member(organisation_id));
CREATE POLICY checklist_write ON public.bid_checklist_items
    FOR ALL USING (public.has_org_role(organisation_id, ARRAY['owner', 'admin', 'member']))
    WITH CHECK (public.has_org_role(organisation_id, ARRAY['owner', 'admin', 'member']));

CREATE POLICY saved_searches_select ON public.saved_searches
    FOR SELECT USING (public.is_org_member(organisation_id));
CREATE POLICY saved_searches_write ON public.saved_searches
    FOR ALL USING (user_id = auth.uid() AND public.is_org_member(organisation_id))
    WITH CHECK (user_id = auth.uid() AND public.is_org_member(organisation_id));

CREATE POLICY notifications_select_self ON public.notifications
    FOR SELECT USING (user_id = auth.uid());
CREATE POLICY notifications_update_self ON public.notifications
    FOR UPDATE USING (user_id = auth.uid())
    WITH CHECK (user_id = auth.uid());

CREATE POLICY subscriptions_select_member ON public.subscriptions
    FOR SELECT USING (public.is_org_member(organisation_id) OR public.is_platform_admin());
-- Subscription mutations are strictly performed server-side by service_role after verified webhooks.

CREATE POLICY usage_events_select_member ON public.usage_events
    FOR SELECT USING (public.is_org_member(organisation_id) OR public.is_platform_admin());

CREATE POLICY audit_logs_select_admin ON public.audit_logs
    FOR SELECT USING (public.has_org_role(organisation_id, ARRAY['owner', 'admin']) OR public.is_platform_admin());
