# AI Gold-Standard Evaluation Kit (`ai/evaluation/`)

Build a manually verified dataset of **100 real permitted tender PDFs** (Milestone 4) — never commit confidential/employer documents or unpermitted portal dumps here.

Target split:
- **30 IT / Software tenders** (launch primary)
- **30 Consultancy / PMU / PMC / DPR tenders** (launch primary)
- **40 Civil / Infrastructure tenders** (Phase 2 readiness)

Each annotated record conforms to [`gold_schema.json`](gold_schema.json).

## Launch Quality Gates

| Metric | Target |
|---|---|
| Tender title extraction | ≥ 98% |
| Submission deadline extraction | ≥ 99% |
| Financial value extraction | ≥ 95% |
| Mandatory clause recall | ≥ 95% |
| Source-page attribution (critical fields) | **100%** |
| Duplicate detection precision | ≥ 98% |
| Alert delivery success | ≥ 99% |

These are engineering acceptance targets, not achieved performance claims.
