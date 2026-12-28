# 09 — Testing & Verification Strategy

**Rule:** Never mark a subsystem complete simply because code compiles. Every milestone requires automated checks, explicit failure-path tests, and recorded test output.

## 1. Testing Pyramid

| Layer | Scope | Tooling | Target Milestone |
|---|---|---|---|
| Spec & contract validation | JSON Schemas, taxonomy consistency, SQL snapshot sync, doc endpoint count | `scripts/validate_specs.py` | **M1 (live)** |
| Unit tests | Eligibility hard gates & scoring, extraction Pydantic validators, auth JWT/role guards, connector compliance guards | `pytest` | **M1 (live)** |
| Database & RLS tests | Cross-tenant isolation (`org_A` vs `org_B`), cascade deletes, unique constraints, FTS search queries | Supabase local / Docker Postgres + `pytest` | M2 |
| Connector contract tests | Fixtures of permitted responses, idempotent upserts, dedup grouping, disabled-source refusal | `pytest` | M3 |
| AI gold-standard eval | 100 manually verified PDFs (30 IT, 30 Consultancy, 40 Civil) scored against `ai/evaluation/gold_schema.json` | Python eval harness | M4 |
| API integration & billing | Auth flows, signed URL issuance, Razorpay webhook HMAC + duplicate replay idempotency | `pytest` + `httpx` | M2–M5 |
| UI E2E smoke tests | Signup → profile → search → detail → save → checklist | Playwright | M5 |

## 2. Critical Acceptance Suites (Non-Negotiable)

### A. Auth & Multi-Tenant Isolation
- Missing/expired/tampered JWT → `401`.
- Wrong org header (`X-Organisation-Id` user doesn't belong to) → `403`.
- Member role calling admin-only endpoint (`DELETE member`, `POST billing/checkout`, `/admin/*`) → `403`.
- Cross-org document signed-URL request → `403`/`404` and zero signed URL leaked.

### B. Eligibility Engine
- Mandatory `FAIL` overrides high weighted score (e.g., 85+/100 still returns `NOT_ELIGIBLE_ON_KNOWN_CRITERIA`).
- Missing company evidence yields `UNKNOWN` (never `PASS`).
- Expired certification yields `REVIEW` or `FAIL` depending on strictness (never `PASS`).
- Empty requirements or null critical criteria yield `INSUFFICIENT_DATA`.
- Dimension weights always sum to exactly `100`.
- Weighted score stays bounded in `[0, 100]`.

### C. AI Extraction & Non-Inference
- Missing EMD / missing deadline stays `null` and appears in `missing_fields`.
- Critical field lacking `evidence_page >= 1` fails strict attribution check.
- `estimated_value` and `minimum_turnover` remain distinct fields.
- Date inversion (`submission_deadline < publication_date`) triggers validation warning.
- Duplicate corrigendum produces conflict entry instead of silently overwriting.

### D. Billing & Notifications
- Invalid Razorpay HMAC signature → `400`/`401`, no DB mutation.
- Replayed `provider_event_id` → `200` no-op (idempotent).
- Duplicate notification `dedup_key` → skipped cleanly.

## 3. Launch Quality Gates

From `docs/05_AI_EXTRACTION_SPEC.md` and `docs/04_DATA_SOURCE_REGISTER.md`:
- Title extraction ≥ 98%
- Submission deadline extraction ≥ 99%
- Financial value extraction ≥ 95%
- Mandatory clause recall ≥ 95%
- Source-page attribution for critical fields = 100%
- Duplicate detection precision ≥ 98%
- Alert delivery success ≥ 99%

## 4. CI Pipeline Plan (GitHub Actions — Milestone 2+)

On every PR to `main`/`master`:
1. `make validate` (specs, JSON schemas, SQL sync)
2. `make lint` (`ruff check`)
3. `make test` (`pytest`)
4. Postgres migration dry-run + RLS test matrix (once Supabase/Docker Postgres job added)
5. Frontend `tsc --noEmit` & `next build` (once `apps/web` initialized)
6. Secret scanning check (prevent committing `.env`/keys)

## 5. Milestone 1 Test Record Policy

Each milestone summary must report:
1. Files created/modified
2. Architecture changes
3. Commands actually executed
4. Exact pass/fail results
5. Known gaps & what remains untested
