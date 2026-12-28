# 04 — Data Source Register & Acquisition Policy

Maintaining **accurate, fresh, and legally usable** procurement data is BidSutra's hardest engineering challenge. This register is the single source of truth governing whether a connector may run.

## 1. Hard Compliance Policy

- Do **not** assume that a publicly viewable tender portal permits bulk scraping, automated republishing, or commercial redistribution.
- **Strictly prohibited:** CAPTCHA bypass, login/authentication circumvention, hidden/undocumented API exploitation, user-agent spoofing, or uncontrolled high-frequency crawling.
- Every connector must start **disabled** (`is_enabled = false`) and remain stubbed until its legal terms, access method, and rate limits are verified and recorded below.
- If a portal restricts automated collection, switch to: (a) an authorised feed/API, (b) a licensed data provider, (c) a formal partnership, or (d) a manual upload / official source-link workflow.
- Always display the official portal URL and note that the publishing authority's document prevails.

## 2. Source Access Register

| Code | Portal Name | Official URL | Release | Access Method | Auth Required | Redistribution | Document Download | Refresh Target | Status | Last Terms Review |
|---|---|---|---|---|---|---|---|---|---|---|
| `cppp` | Central Public Procurement Portal (CPPP / eProcure) | https://eprocure.gov.in | **MVP** | To verify (public XML/export if offered, licensed feed, or manual link + permitted doc retrieval) | No for public listings | **Unknown — review pending** | **Unknown — review pending** | Daily (closer near deadline if permitted) | `PENDING_REVIEW` (`is_enabled=false`) | Not yet reviewed |
| `maharashtra` | Maharashtra eTendering Portal | https://mahatenders.gov.in | **MVP** | To verify (permitted retrieval / manual source-link workflow pending ToS review) | No for public listings | **Unknown — review pending** | **Unknown — review pending** | Daily (closer near deadline if permitted) | `PENDING_REVIEW` (`is_enabled=false`) | Not yet reviewed |
| `gem` | Government e-Marketplace (GeM) | https://gem.gov.in | Phase 2 | Official/partnered access or licensed provider only | TBD | Unknown | Unknown | Daily | `PLANNED` | — |
| `state_other` | Other State GePNIC Portals | https://gepnic.gov.in | Phase 2 | Per-state register entry required | TBD | Unknown | Unknown | Daily | `PLANNED` | — |
| `psu` | PSU Procurement Portals | Per PSU | Phase 2 | Per-PSU register entry required | TBD | Unknown | Unknown | Daily | `PLANNED` | — |
| `municipal` | Municipal Corporation Portals | Per ULB | Phase 2 | Per-ULB register entry required | TBD | Unknown | Unknown | Daily | `PLANNED` | — |
| `world_bank` | World Bank Procurement | https://projects.worldbank.org/en/projects-operations/procurement | Phase 3 | Official World Bank API / open data terms check | No | Review open-data terms | Review | Daily | `PLANNED` | — |
| `adb` | Asian Development Bank Procurement | https://www.adb.org/projects/tenders | Phase 3 | Terms & feed review | TBD | Unknown | Unknown | Daily | `PLANNED` | — |
| `ungm` | UN Global Marketplace (UNGM) | https://www.ungm.org | Phase 3 | Official subscription/API check | TBD | Unknown | Unknown | Daily | `PLANNED` | — |
| `us_sam` | US SAM.gov | https://sam.gov | Phase 3 | Official SAM.gov public API (key required) | API key | Verify federal terms | Verify | Daily | `PLANNED` | — |
| `eu_ted` | EU Tenders Electronic Daily (TED) | https://ted.europa.eu | Phase 3 | Official TED API / Open Data | Optional | Verify EU reuse notice | Verify | Daily | `PLANNED` | — |
| `uk_fts` | UK Find a Tender | https://www.find-tender.service.gov.uk | Phase 3 | Official OCDS API | No | OGL v3 check | Verify | Daily | `PLANNED` | — |

> **CPPP note:** The CPPP disclaimer states tender information is maintained by relevant publishing authorities and users must verify authenticity and validity directly with the original authority. BidSutra surfaces official links prominently and never claims to replace them.

## 3. Canonical Deduplication Strategy

The same tender can appear across multiple portals or reposted corrigenda.

1. Compute normalised fields:
   - `normalised_ref_no`: uppercase, strip whitespace/punctuation variants except alphanumeric & `/`.
   - `buyer_normalised`: lowercase, collapse common tokens (`dept.`, `department`, `govt.`, `government`).
   - `pub_year`: year derived from `published_at`.
   - `doc_sha256`: SHA-256 hash of primary NIT/RFP binary when available.
2. Canonical group matching tiers (highest to lowest):
   - **Exact doc fingerprint match** (`confidence = 1.00`, auto-group only if same buyer or ref no).
   - **Normalised ref no + buyer match + same year** (`confidence = 0.95`, auto-group).
   - **Normalised ref no + similar closing date** (`confidence = 0.75`, flag `needs_admin_review = true`).
   - **Title similarity only** — **never auto-merge**; log candidate pair for admin QA.
3. Preserve every source-specific `tender_sources` record even after grouping.

## 4. Refresh Targets (Internal SLOs)

| Event | Target | Notes |
|---|---|---|
| New tender detection | Daily initially | Subject to portal Terms & rate limits |
| Saved tender recheck | Daily | Higher cadence near deadline only where permitted |
| Amendment detection | Daily (more often T-72h if permitted) | Logs `tender_events` |
| Closing date verification | Every refresh | Updates `last_verified_at` |
| Document extraction | < 30 min after successful ingestion | Async `job_queue` |
| Failed source connection | Immediate admin alert | After 2 consecutive failures |

These are internal engineering targets, **not** guarantees about official portal update schedules.

## 5. Data Quality Score (0–100)

Calculated deterministically whenever a tender is upserted or verified:

| Component | Max Points | Rule |
|---|---|---|
| Source authenticity | 25 | Official portal verified (`25`), authorised provider (`20`), manual user upload (`10`) |
| Field completeness | 20 | Title, buyer, ref no, sector, procurement type, region, estimated value (proportional) |
| Document availability | 20 | Primary NIT/RFP stored & hashed (`20`), source link only (`10`), none (`0`) |
| Deadline verification | 20 | Confirmed non-null `submission_deadline_at` checked within 48h (`20`), older check (`10`), **missing (`0` — cap total score at 65, cannot be `verified`)** |
| Duplicate confidence | 10 | Unique or high-confidence group (`10`), pending review (`4`) |
| Freshness | 5 | Checked ≤ 24h (`5`), ≤ 72h (`3`), > 72h (`0`) |

**Hard rule:** A tender with `submission_deadline_at IS NULL` can **never** carry `verification_status = 'verified'`.
