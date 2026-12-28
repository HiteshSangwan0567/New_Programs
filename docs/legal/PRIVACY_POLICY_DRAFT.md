# BidSutra — Privacy Policy (DRAFT)

> **Status: DRAFT — Legal Counsel Review Required Before Commercial Launch.**
> Designed toward the **Digital Personal Data Protection Act, 2023 (DPDP Act)** and **DPDP Rules, 2025** (phased commencement provisions apply; verify effective dates with qualified Indian legal counsel).

## 1. Independent Service Notice
BidSutra is a private software-as-a-service platform operated independently. It is **not** affiliated with or endorsed by the Government of India, GeM, CPPP/eProcure, or any State Government e-procurement portal.

## 2. Categories of Personal & Business Data Processed
- **Account data:** Name, business email address, authentication identifier, organisation membership role.
- **Organisation & company profile data:** Legal name, masked/stored GSTIN/PAN, sector, location, turnover, past project records, and certification metadata.
- **Private vault documents:** User-uploaded compliance evidence (incorporation, GST/PAN, financials, work orders, certificates) stored privately under tenant-scoped prefixes (`<organisation_id>/<company_id>/...`).
- **Operational & billing metadata:** Subscription plan status, webhook event IDs (payment card details are never stored by BidSutra), notification preferences, and security audit logs.

## 3. Purpose Limitation & Processing Grounds
Data is processed solely to provide tender discovery, structured document analysis, indicative eligibility matching, amendment alerts, bid-readiness checklists, subscription billing, and platform security. BidSutra does not sell customer data or share private company documents across tenants.

## 4. Sub-Processors & Security Controls
- Row-Level Security (RLS) enforced across 30/30 PostgreSQL tables.
- TLS encryption in transit; short-lived signed URLs for private vault access (no public bucket URLs).
- Audit logging for document access, human eligibility overrides, and admin actions.
- Before launch, list active sub-processors (database/auth host, email provider, payment gateway, AI model provider) and verify DPA terms and data-residency commitments.

## 5. Data Principal Rights & Deletion
Users may request access, correction, export, or deletion of personal data and uploaded company documents, subject to statutory retention obligations (such as tax/billing records). Self-service account/document deletion workflows must be enabled before accepting paying customers.

## 6. Grievance Contact (Populate Before Launch)
- **Entity Name:** `[TBD — Registered Legal Entity]`
- **Grievance Officer / Privacy Contact:** `[TBD — privacy@your-domain.in]`
- **Response SLA:** `[TBD — per applicable DPDP Rules]`
