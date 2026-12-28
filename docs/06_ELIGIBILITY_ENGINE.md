# 06 — Eligibility Matching & Scoring Engine

**Core rule:** Never let an LLM decide whether a company is eligible. Use a **deterministic rules engine** backed by structured company evidence, AI-assisted requirement extraction, semantic similarity for project alignment, and explicit human confirmation for ambiguous clauses.

Reference implementation: [`apps/api/services/eligibility_engine.py`](../apps/api/services/eligibility_engine.py).  
Taxonomy: [`ai/matching/taxonomy.json`](../ai/matching/taxonomy.json).

## 1. Hybrid Architecture

1. **Deterministic Rules Layer (Hard Gates):** Evaluates objective mandatory criteria (`turnover`, `net_worth`, `years_experience`, `mandatory_certification`, `registration`, `blacklisting_status`, `geography_office`).
2. **Semantic Alignment Layer (Scoring Input):** Vector similarity / structured tag matching between company past projects/sectors and tender scope (never overrides a hard gate).
3. **Human Review Layer:** Ambiguous clauses (`similar_experience` nuances, subjective technical criteria, expired certificates, JV exceptions) resolve to `REVIEW` or `UNKNOWN` — never silently pass.

## 2. Status & Decision Vocabulary

### Per-Requirement Status
| Status | Meaning |
|---|---|
| `PASS` | Verified company evidence satisfies the requirement threshold/condition |
| `FAIL` | Verified company evidence explicitly falls short of a known requirement |
| `UNKNOWN` | No evidence on file in company profile, or tender requirement value is unverified/missing |
| `REVIEW` | Evidence exists or clause is subjective/expiring and requires human confirmation |
| `NOT_APPLICABLE` | Requirement explicitly conditional (e.g., JV-only) and not triggered |

### Overall Tender Assessment Decision (Hard Gates Override Score)
Priority order (first match wins):
1. If any **mandatory** requirement has status `FAIL` → **`NOT_ELIGIBLE_ON_KNOWN_CRITERIA`** (even if weighted score is 90/100!).
2. Else if zero requirements exist or critical tender fields are unverified → **`INSUFFICIENT_DATA`**.
3. Else if any **mandatory** requirement has status `UNKNOWN` or `REVIEW` → **`HUMAN_REVIEW_REQUIRED`**.
4. Else → **`POTENTIAL_MATCH`** (still **never** labeled "legally eligible" — always accompanied by disclaimer to verify against official RFP).

## 3. Weighted Indicative Compatibility Score (0–100)

| Dimension | Weight | Evaluation Basis |
|---|---|---|
| `financial` | **25%** | Average/annual turnover, net worth, solvency headroom ratio |
| `technical_experience` | **25%** | Matching similar project count, value thresholds, govt experience |
| `sector_alignment` | **15%** | Overlap between tender sector/sub-sector and company capability tags (+ semantic score once embeddings live) |
| `geographical` | **10%** | Registered/branch state match, local presence requirement |
| `certifications` | **10%** | Active unexpired ISO/CMMI/MSME/statutory certs matching tender |
| `human_resources` | **10%** | Employee count and key role coverage (crucial for PMU/PMC/DPR) |
| `other` | **5%** | Operational/commercial/compliance checklist completeness |
| **Total** | **100%** | Weighted sum across dimensions (0–100) |

Note on missing data: An `UNKNOWN` requirement scores **`0.0` (unearned)** or conservative **`null`/excluded denominator**? BidSutra uses **conservative 0.0 credit for unearned criteria** while reporting `coverage_percent` alongside `weighted_score`, so a sparse profile cannot inflate its match score artificially.

## 4. Requirement Taxonomy (9 Reusable Categories)

Defined in [`ai/matching/taxonomy.json`](../ai/matching/taxonomy.json):
1. `financial` — annual/avg turnover, net worth, solvency, liquidity, positive net profit
2. `experience` — similar work count, single/double/triple project value rules (e.g., 1×80%, 2×50%, 3×40%), govt client experience, years in operation
3. `legal` — incorporation, GSTIN, PAN, MSME/Udyam, DPIIT startup, statutory registrations
4. `technical` — tech stack, cloud/cybersecurity posture, ISO/CMMI/STQC certifications, domain deliverables
5. `human_resources` — headcount, certified team leads, PMU/PMC key experts
6. `geography` — state presence, local office within X days, jurisdiction
7. `operational` — equipment, delivery centers, helpdesk/SOC facilities
8. `commercial` — EMD, tender fee, PBG, EMD exemption eligibility (MSE/Startup)
9. `compliance` — non-blacklisting declaration, conflict-of-interest, local content (Make in India), Land Border Rule declarations

## 5. v1 Vertical-Specific Rules

### IT & Software Tenders
- Check `ISO 9001`, `ISO 27001`, `CMMI Level 3/5`, `CERT-In` empanelment where required.
- Differentiate OEM Authorization Form (MAF) needs from direct software development services (emit `REVIEW` when MAF appears).
- Handle MSE / DPIIT Startup turnover & prior-experience relaxations as `REVIEW` (never auto-`PASS`, since tender clauses may restrict exemptions for quality/critical IT).

### Consultancy, PMU, PMC & DPR Tenders
- Distinguish **turnover from consultancy services** vs total company turnover (if profile only has total turnover, mark `REVIEW`).
- Evaluate key expert count & CV availability separately from firm headcount.
- Recognize `QCBS` (e.g., 70:30 or 80:20) and `min_technical_score` gates as advisory flags.

## 6. Worked Example (Illustrative Only)

Company: *ABC Technology Solutions Pvt Ltd* (Demo) — Turnover ₹8 Cr, 7 yrs, IT services, Maharashtra, 65 employees, ISO 9001 (valid) & ISO 27001 (expiring in 15 days), 4 govt projects.
- Tender requires: Turnover ≥ ₹5 Cr (`PASS`), 3 similar projects (`REVIEW` — scope similarity needs confirmation), ISO 27001 valid (`REVIEW` — expires before assumed contract period), Incorporation/GST (`PASS`), State presence MH (`PASS`).
- Weighted indicative score: `82/100` (illustrative), `mandatory_failures_count = 0`, `review_count = 2`.
- Decision: **`HUMAN_REVIEW_REQUIRED`** — *"Review similar-project scope and ISO 27001 renewal timeline before proceeding."*

## 7. Auditability & Human Overrides

Users may override a `REVIEW` or `UNKNOWN` status (e.g., confirming a project qualifies as "similar work") with a mandatory `human_override_note`. Overrides are stored in `eligibility_evidence`, logged to `audit_logs`, and **never** alter the underlying tender requirement or hide the original automated status.
