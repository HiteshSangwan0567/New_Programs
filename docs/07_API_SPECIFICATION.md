# 07 — API Specification (`/api/v1`)

Base URL: `/api/v1` (FastAPI). All endpoints return JSON using consistent envelope/error structures.

## 1. Conventions

- **Authentication:** `Authorization: Bearer <supabase_access_token>` required unless marked `Public` or `Webhook (HMAC)`.
- **Tenant scoping:** Active organisation resolved from `X-Organisation-Id` header (validated against `organisation_members`) or user's default organisation.
- **Pagination:** Cursor or offset (`?page=1&page_size=20`, max `page_size=100`); response includes `{items, total, page, page_size}`.
- **Idempotency:** Write endpoints that trigger payments, analyses, or emails accept `Idempotency-Key`.
- **Standard Error Shape:**
  ```json
  {
    "error": {
      "code": "FORBIDDEN_TENANT_ACCESS",
      "message": "Caller is not a member of the requested organisation.",
      "request_id": "req_01J...",
      "details": {}
    }
  }
  ```
- **Common HTTP Statuses:** `200`, `201`, `202` (async job queued), `400`, `401`, `402` (entitlement exceeded), `403`, `404`, `409` (conflict/duplicate), `422`, `429`, `500`.

## 2. Endpoint Catalogue (48 Endpoints)

### A. Health & Meta (2)
| # | Method | Path | Auth | Purpose |
|---|---|---|---|---|
| 1 | `GET` | `/api/v1/health` | Public | Service liveness & Milestone/version status |
| 2 | `GET` | `/api/v1/sources` | Public | Live source register summary & coverage disclosure (never exposes credentials) |

### B. Auth & User Profile (2)
| # | Method | Path | Auth | Purpose |
|---|---|---|---|---|
| 3 | `POST` | `/api/v1/auth/profile` | User | Create/sync `users` profile row after Supabase Auth signup & bootstrap default org |
| 4 | `GET` | `/api/v1/auth/me` | User | Return caller profile, memberships, active org, and effective plan entitlements |

### C. Organisations & Members (4)
| # | Method | Path | Auth | Purpose |
|---|---|---|---|---|
| 5 | `POST` | `/api/v1/organisations` | User | Create a new organisation (creator assigned `owner`) |
| 6 | `GET` | `/api/v1/organisations/current` | Member | Get active org details, GSTIN/PAN masked metadata, seats |
| 7 | `POST` | `/api/v1/organisations/{org_id}/members` | Owner/Admin | Invite/add member by email with role (`admin`/`member`/`viewer`), enforces seat cap |
| 8 | `DELETE` | `/api/v1/organisations/{org_id}/members/{user_id}` | Owner/Admin | Revoke member access (cannot remove last `owner`) |

### D. Company Profiles, Experience, Certifications & Private Vault (10)
| # | Method | Path | Auth | Purpose |
|---|---|---|---|---|
| 9 | `POST` | `/api/v1/companies` | Member | Create company intelligence profile (enforces plan profile limit) |
| 10 | `GET` | `/api/v1/companies` | Member | List company profiles belonging to active org |
| 11 | `GET` | `/api/v1/companies/{id}` | Member | Get full profile including experience & certification summaries |
| 12 | `PATCH` | `/api/v1/companies/{id}` | Admin/Member | Update turnover, sectors, headcount, state presence, etc. |
| 13 | `POST` | `/api/v1/companies/{id}/experience` | Admin/Member | Add past project / work order record |
| 14 | `DELETE` | `/api/v1/companies/{id}/experience/{exp_id}` | Admin/Member | Delete past project record |
| 15 | `POST` | `/api/v1/companies/{id}/certifications` | Admin/Member | Add ISO/CMMI/MSME/startup certification with expiry date |
| 16 | `POST` | `/api/v1/companies/{id}/documents/upload-url` | Admin/Member | Issue short-lived signed upload URL for private Storage bucket (validates MIME/size) |
| 17 | `POST` | `/api/v1/companies/{id}/documents` | Admin/Member | Finalize metadata row (`sha256_hash`, category, `valid_until`) after upload |
| 18 | `GET` | `/api/v1/companies/{id}/documents/{doc_id}/signed-url` | Member | Issue short-lived (60–300s) signed download URL; logs audit event |

### E. Tenders, Discovery & Saved Searches (6)
| # | Method | Path | Auth | Purpose |
|---|---|---|---|---|
| 19 | `GET` | `/api/v1/tenders` | Public* | Search & filter tenders (`q`, `exclude`, `state`, `dept`, `sector`, `min_value`, `max_value`, `type`, `deadline_days`, `status`, `ref_no`, `buyer_id`, `include_demo`). *Unauthenticated returns summary fields only |
| 20 | `GET` | `/api/v1/tenders/{id}` | Public* | Tender detail with source provenance, quality score, official URL, disclaimer. *Full requirements gated |
| 21 | `GET` | `/api/v1/tenders/{id}/documents` | User | List versioned tender docs & official links (signed URL if stored & permitted) |
| 22 | `GET` | `/api/v1/tenders/{id}/events` | User | Chronological corrigenda, deadline changes, EMD changes, clause diffs |
| 23 | `POST` | `/api/v1/saved-searches` | Member | Save search filter preset & email alert flag |
| 24 | `GET` | `/api/v1/saved-searches` | Member | List active org's saved searches |

### F. AI Tender Extraction & Analysis (2)
| # | Method | Path | Auth | Purpose |
|---|---|---|---|---|
| 25 | `POST` | `/api/v1/tenders/{id}/analyse` | Member | Enqueue or return cached structured AI extraction (meters `ai_analysis` usage) |
| 26 | `GET` | `/api/v1/tenders/{id}/extraction` | Member | Return latest validated extraction JSON, `missing_fields`, `conflicts`, page refs |

### G. Eligibility & Matching Engine (4)
| # | Method | Path | Auth | Purpose |
|---|---|---|---|---|
| 27 | `POST` | `/api/v1/companies/{id}/match` | Member | Run deterministic eligibility + scoring against a specific `tender_id` or top active tenders (`202` if batch) |
| 28 | `GET` | `/api/v1/companies/{id}/matches` | Member | Ranked matches filtered by `decision`, `min_score`, `sector`, `deadline_days` |
| 29 | `GET` | `/api/v1/assessments/{assessment_id}` | Member | Detailed per-requirement `PASS`/`FAIL`/`UNKNOWN`/`REVIEW` trace with source quote & company evidence |
| 30 | `PATCH` | `/api/v1/assessments/{assessment_id}/evidence/{evidence_id}/override` | Admin/Member | Record human confirmation override + mandatory note (audited; preserves original engine output) |

### H. Saved Tenders & Bid-Readiness Workspace (5)
| # | Method | Path | Auth | Purpose |
|---|---|---|---|---|
| 31 | `POST` | `/api/v1/tenders/{id}/save` | Member | Save tender to org watchlist (auto-generates initial checklist from requirements; checks plan cap) |
| 32 | `GET` | `/api/v1/saved-tenders` | Member | List saved tenders filtered by stage (`evaluating`/`go`/`preparing`/`submitted`/`no_go`) |
| 33 | `PATCH` | `/api/v1/saved-tenders/{saved_id}` | Admin/Member | Update stage, owner assignee, or internal notes |
| 34 | `GET` | `/api/v1/saved-tenders/{saved_id}/checklist` | Member | Return compliance matrix, linked company docs, missing/expired flags |
| 35 | `PATCH` | `/api/v1/saved-tenders/{saved_id}/checklist/{item_id}` | Admin/Member | Update item status, link company doc, assign owner, set due date |

### I. Calendar & Notifications (4)
| # | Method | Path | Auth | Purpose |
|---|---|---|---|---|
| 36 | `GET` | `/api/v1/calendar` | Member | Deadlines (pre-bid, query, submission, opening, cert expiries) for `[from, to]` ISO range |
| 37 | `GET` | `/api/v1/notifications` | User | Paginated notification history & unread count |
| 38 | `PATCH` | `/api/v1/notifications/{id}/read` | User | Mark notification read |
| 39 | `PATCH` | `/api/v1/notifications/preferences` | User | Configure daily email digest time & alert event toggles |

### J. Billing, Entitlements & Webhooks (4)
| # | Method | Path | Auth | Purpose |
|---|---|---|---|---|
| 40 | `GET` | `/api/v1/billing/plans` | Public | Plan catalogue (Free, Starter, Professional, Team, Founding offer status) |
| 41 | `GET` | `/api/v1/billing/subscription` | Member | Current org subscription, renewal period, and live usage vs limits |
| 42 | `POST` | `/api/v1/billing/checkout` | Owner/Admin | Create Razorpay subscription/order checkout payload (never trusts client-supplied price) |
| 43 | `POST` | `/api/v1/webhooks/razorpay` | Webhook (HMAC) | Verify `X-Razorpay-Signature`, store idempotently in `billing_webhook_events`, reconcile subscription |

### K. Admin & Data QA Console (5)
| # | Method | Path | Auth | Purpose |
|---|---|---|---|---|
| 44 | `GET` | `/api/v1/admin/sources/status` | Platform Admin | Connector enablement, last run time, consecutive failure counts |
| 45 | `POST` | `/api/v1/admin/sources/{code}/trigger` | Platform Admin | Enqueue compliant ingestion run (refuses disabled sources) |
| 46 | `GET` | `/api/v1/admin/ingestion-runs` | Platform Admin | Inspect run logs, counts, errors |
| 47 | `GET` | `/api/v1/admin/dedup-review` | Platform Admin | List uncertain `canonical_tender_groups` flagged for manual review |
| 48 | `POST` | `/api/v1/admin/dedup-review/{group_id}/resolve` | Platform Admin | Confirm merge or split canonical group (audited) |

## 3. Rate Limits (Launch Defaults)

| Tier | Limit |
|---|---|
| Public read (`GET /tenders`) | 60 req / min / IP |
| Authenticated API | 180 req / min / user |
| AI analysis trigger (`POST /tenders/{id}/analyse`) | Plan quota + 10 req / min / org |
| Webhook endpoint | 120 req / min (strict HMAC check before DB write) |
