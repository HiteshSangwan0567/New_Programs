# BidSutra — Data Retention & Breach Response Policy (DRAFT)

> **Status: DRAFT — Review with Legal Counsel Before Commercial Launch.**

## 1. Retention Schedule (Proposed Defaults)
| Data Category | Proposed Retention | Notes |
|---|---|---|
| Active company documents & profiles | Duration of active subscription | Deleted upon customer request or account closure |
| Closed / cancelled account data | 30-day recovery window, then purge | Except statutory financial records |
| Billing invoices & webhook event records | Per Indian tax/accounting law (typically 8 FYs) | Store minimal reconciliation fields |
| Security & admin audit logs | 12–24 months | Append-only operational telemetry |
| Public tender metadata & version history | Rolling archive for buyer/amendment tracking | Verify source redistribution terms |

## 2. Incident & Breach Response Checklist
1. **Contain:** Revoke compromised keys/JWT secrets, disable affected connector or bucket prefix, snapshot logs.
2. **Assess:** Identify affected organisations, data categories, document access logs, and root cause.
3. **Notify:** Follow applicable statutory notification timelines (DPDP Act/Rules, CERT-In directions if applicable) and notify affected customers with remediation steps.
4. **Remediate & Document:** Patch root cause, add regression test, rotate all secrets, record post-mortem in internal incident register.

## 3. Employment & IP Separation Check (Founder Pre-Launch Gate)
- Use personal hardware, accounts, repository, cloud billing, and budget (₹10,000 cap).
- Do not reuse employer/client code, confidential tender PDFs, internal datasets, or paid licences.
- Obtain any required employment-agreement approvals before commercial launch.
