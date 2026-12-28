# 05 — AI Tender Document Intelligence Specification

BidSutra does **not** implement a generic RAG chatbot. It implements a deterministic-first, **multi-stage structured extraction pipeline** grounded in page-level evidence.

## 1. Processing Pipeline Stages

1. **Document ingestion:** Verify `docs_download_allowed` for source → store raw file in private Supabase Storage (`tender-documents-private/{tender_id}/{version}/{filename}`) → compute SHA-256 → skip if unchanged.
2. **Document classification:** Classify file as `NIT`, `RFP`, `BOQ`, `CORRIGENDUM`, `ELIGIBILITY`, `ANNEXURE`, or `OTHER` (filename heuristics + first-2-page LLM classifier prompt `ai/prompts/classification_v1.md`).
3. **Text & table extraction:**
   - Primary: `PyMuPDF` (`fitz`) preserving `page_number` (1-indexed), bounding sections, headings, and table rows.
   - Fallback: `Tesseract` OCR (English `eng` for v1) for scanned pages where extracted text density < 40 chars/page. Record `is_ocr_used = true` and lower initial confidence ceiling by 0.10 until validated.
4. **Requirement & metadata extraction:** Provider-abstracted LLM call (`ai/prompts/extraction_v1.md`) constrained to JSON Schema [`ai/extraction/schema.json`](../ai/extraction/schema.json). Long RFPs (> 40 pages) are processed section-by-section (NIT/Data Sheet → Eligibility/PQ → Scope/Tech → Commercial/Forms → BOQ) and merged.
5. **Deterministic structured validation:**
   - Validate JSON strictly against Pydantic / JSON Schema.
   - Check date ordering (`publication_date <= pre_bid_date <= submission_deadline <= opening_date` where present).
   - Check currency units (`lakhs` = ×100,000; `crores` = ×10,000,000; explicit INR normalization).
   - Flag suspicious ratios (e.g., EMD > estimated value, turnover == estimated value without explicit wording).
   - Populate `missing_fields` for every null critical field.
   - Cross-check values across prior versions and corrigenda → emit `conflicts[]`.
6. **Persist & index:** Save immutable versioned row in `tender_extractions`; materialise rows into `tender_requirements` referencing `taxonomy_code`; update `tenders` summary fields **only** if validation passes and newer corrigendum doesn't conflict.
7. **Evidence verification:** Ensure every critical field and mandatory requirement has `evidence_page >= 1` and non-empty `verbatim_text`. Missing attribution automatically sets `needs_review = true`.

## 2. Structured Extraction Schema Contract

Canonical machine-readable contract: [`ai/extraction/schema.json`](../ai/extraction/schema.json).  
Python mirror: [`apps/api/schemas/extraction.py`](../apps/api/schemas/extraction.py).

Top-level keys:
- `schema_version`, `tender_id`, `source_document_hash`, `is_demo`
- `identification` (`title`, `reference_no`, `buyer`, `department`, `sector`, `procurement_type`, `geography`, `evidence`)
- `financial` (`currency`, `estimated_value`, `emd`, `tender_fee`, `pbg_percent`, `document_cost`, each wrapping `{value, raw_text, evidence_page, clause_ref, confidence}`)
- `dates` (`publication_date`, `pre_bid_date`, `query_deadline`, `submission_deadline`, `opening_date`, `timezone`, each with evidence)
- `contract` (`duration_months`, `deliverables`, `payment_terms`)
- `eligibility` (`minimum_turnover`, `net_worth`, `similar_projects`, `certifications`, `local_presence`, `hr_requirements`)
- `requirements[]` (mapped to `ai/matching/taxonomy.json`, mandatory flag, structured comparison operator/value/unit/period, page, clause, verbatim text)
- `submission_documents[]` (forms, annexures, declarations, statutory docs)
- `evaluation_criteria` (`method` e.g. QCBS/L1/LCS, `technical_weight`, `financial_weight`, `min_technical_score`)
- `boq_items[]` (item description, unit, quantity, estimated rate when published)
- `missing_fields[]`, `conflicts[]`, `confidence`, `warnings[]`

## 3. Strict Non-Inference Rules

1. **Never infer a missing EMD**, tender fee, PBG, or exemption. Emit `null` and add `"financial.emd"` to `missing_fields`.
2. **Never silently assume a submission deadline** or year/time (e.g., if time is missing, mark partial/unverified; do not assume `23:59`).
3. **Distinguish estimated project value from minimum turnover** requirement — store in distinct objects with separate source quotes.
4. **Distinguish annual turnover from average annual turnover** (`metric_type`: `annual_each_year` vs `average_annual` vs `cumulative`) and capture `period_years` + explicit FY labels if given (e.g., `FY 2022-23, 2023-24, 2024-25`).
5. **Distinguish similar work from any past work** (`similarity_scope`: `similar_sector_and_value` vs `any_government` vs `any_work`).
6. **Preserve exact source wording** (`verbatim_text`) alongside normalized numbers.
7. **Capture page and clause references** for every extracted requirement.
8. **Flag conflicts across corrigenda** explicitly — never overwrite earlier clause history silently; append to `conflicts[]` and `tender_events`.
9. **Cost & hallucination guardrail:** Cache extractions by `(document_sha256, prompt_version, model)`. Enforce `LLM_MONTHLY_BUDGET_INR` soft/hard circuit breaker.

## 4. Corrigendum Diffing (`ai/prompts/corrigendum_diff_v1.md`)

When a new document version or corrigendum arrives:
- Compare structured fields deterministically first (dates, EMD, tender fee, turnover, experience counts, status).
- Use LLM diff prompt solely to summarize narrative clause changes (`old_text` vs `new_text`) with page references.
- Always link each `tender_events` record to both previous and new `tender_documents` IDs.

## 5. Evaluation Dataset & Launch Quality Gates

Build a manually verified gold-standard set of **100 real permitted tender PDFs** (`ai/evaluation/`):
- **30 IT / Software tenders** (launch primary)
- **30 Consultancy / PMU / PMC / DPR tenders** (launch primary)
- **40 Civil / Infrastructure tenders** (Phase 2 readiness benchmark)

| Metric | Launch Target | Gate Action on Failure |
|---|---|---|
| Tender title extraction | ≥ 98% | Block auto-publish; QA queue |
| Submission deadline extraction | ≥ 99% | Mark `unverified`, hide from "Verified" badge |
| Financial value extraction (est. value / EMD / fee) | ≥ 95% | Flag `needs_review` |
| Mandatory clause recall | ≥ 95% | Prompt tuning before GA |
| Source-page attribution (critical fields) | **100%** | Hard reject — drop unattributed value to `null` + review |
| Duplicate detection precision | ≥ 98% | Require admin confirmation |
| Alert delivery success | ≥ 99% | Retry + error alert |

These are engineering targets — never claim achieved accuracy until measured against the gold-standard suite.
