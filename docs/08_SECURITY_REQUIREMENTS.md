# 08 — Security, Privacy, Legal & IP Requirements

BidSutra handles commercially sensitive documents (audited financials, work orders, GST/PAN, client certificates). Security is mandatory from Milestone 1.

## 1. Authentication & Authorisation

- **Identity:** Supabase Auth issues signed JWTs. FastAPI validates signature, issuer, expiration (`exp`), and audience (`aud`) on every protected request (see `apps/api/middleware/auth.py`).
- **RBAC inside organisations:**
  - `owner`: full access including billing, deleting org/docs, managing members.
  - `admin`: manage members (except removing owner), billing checkout, profiles, docs.
  - `member`: edit company profiles, upload docs, run matches, manage saved tenders/checklists, override assessments.
  - `viewer`: read-only access to tenders, matches, saved items, calendar.
- **Platform Admin:** Separate boolean `is_platform_admin` flag set only via database migration/operator SQL — never writable from client APIs.
- **Negative testing:** Every release must test cross-tenant IDOR attempts (`org_A` requesting `org_B` company, document, assessment, or saved tender returns `403`/`404`).

## 2. Tenant Isolation & Storage Security

- **PostgreSQL RLS:** Enabled on every tenant table (`0002_rls_policies.sql`). Default deny for unauthenticated roles.
- **Service role hygiene:** `SUPABASE_SERVICE_ROLE_KEY` lives **only** in backend API/worker server env — never exposed to `apps/web` or committed to git.
- **Private Storage buckets:**
  - `company-documents-private`: path prefix `{organisation_id}/{company_id}/{uuid}-{safe_filename}`. Public access disabled. Downloads served exclusively via short-lived signed URLs (60–300 seconds) after membership check + audit log write.
  - `tender-documents-private`: path prefix `{tender_id}/{version}/{sha256_prefix}-{safe_filename}`. Only downloaded when `data_sources.docs_download_allowed = true`.
- **Upload controls:** Allowlist MIME types (`application/pdf`, `image/png`, `image/jpeg`, `application/vnd.openxmlformats-officedocument.*`), max size `50 MB`, sanitize filename, verify SHA-256 hash.

## 3. Input Validation, Secrets & Payments

- **Validation:** Strict Pydantic v2 models with bounds on strings, pagination, and numeric fields; parameterized SQL only (never string-concatenated SQL).
- **Secrets:** `.env` gitignored; `.env.example` contains placeholders only; scan commits before push.
- **Razorpay Webhooks:** Verify `X-Razorpay-Signature` using constant-time HMAC-SHA256 comparison (`hmac.compare_digest`) against raw request body and `RAZORPAY_WEBHOOK_SECRET`. Deduplicate by `provider_event_id` in `billing_webhook_events`.
- **Never trust client billing inputs:** Plan amounts and entitlements come strictly from `plans` table server-side.
- **LLM prompt-injection defence:** Treat all tender PDF text as untrusted data inside delimited blocks; LLM outputs are schema-validated JSON only and **never** execute tools, SQL, or eligibility decisions.

## 4. Logging, Audit Trail & Incident Response

- Structured JSON logs with `request_id`, `organisation_id` (UUID only), `route`, `status_code`, `latency_ms`. **Never log** JWTs, API keys, passwords, PAN/GSTIN plaintext, or raw uploaded documents.
- `audit_logs` records: sign-in/org creation, member changes, company doc upload/download/delete, eligibility overrides, billing state transitions, admin source triggers, dedup merges, account/data deletion requests.
- **Breach response playbook (solo founder baseline):**
  1. Detect & contain (rotate keys, revoke affected JWT sessions/tokens, pause affected connector/worker).
  2. Assess scope via `audit_logs` and Supabase logs.
  3. Notify affected customers & regulatory contacts as required under applicable Indian law.
  4. Document root cause and remediation before resuming service.

## 5. DPDP Act, 2023 & DPDP Rules, 2025 Readiness

India's Digital Personal Data Protection Act, 2023 and DPDP Rules, 2025 carry phased commencement provisions (including provisions scheduled through May 2027). Build toward full readiness from day one:
- Clear **Privacy Policy**, **Terms of Service**, and **Data Retention Policy** before paid beta.
- Explicit purpose-limited consent notices at signup and email digest opt-in/unsubscribe.
- Self-service **data export** and **account + document deletion** workflow (hard-delete private storage objects + anonymise audit references where retention isn't legally required).
- Sub-processor inventory (Supabase, Resend, Razorpay, Sentry, LLM provider) with region/transfer disclosures and DPAs where offered.
- Minimise PII: store only business contact info and company documents needed for bid readiness.

## 6. Commercial & Procurement Disclaimers

Required in Terms of Service, site footer, tender views, and PDF/email outputs:
- BidSutra is an independent private information service and is **not** affiliated with or endorsed by the Government of India or any State Government.
- Tender metadata is sourced from identified official portals or authorised sources; the official tender document always prevails.
- AI extractions and eligibility assessments are indicative decision-support tools — not legal, financial, or bidding advice.
- Customers must independently verify deadlines, corrigenda, and eligibility directly on the issuing portal.
- BidSutra does not guarantee awards and does not submit bids.

## 7. Employment & Intellectual Property Separation Checklist

Before commercial launch, the founder must verify:
- [ ] Written review of current employment agreement / outside-business clauses and approvals if required.
- [ ] Zero reuse of employer/client source code, confidential RFPs, internal datasets, paid cloud accounts, or software licenses.
- [ ] All BidSutra assets owned on personal founder hardware, personal GitHub/domain/cloud/payment accounts, and funded strictly within personal budget.
- [ ] Only public/permitted/demo data used during development and customer demos.
