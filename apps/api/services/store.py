"""Development in-memory store with strict tenant isolation and demo seeding.

NOTE: Production persists to Supabase PostgreSQL (database/migrations/0001 + 0002).
Until DATABASE_URL / psycopg driver integration is wired, this store lets Milestone 2
APIs, RBAC boundaries, matching, checklists, and the Next.js workspace run cleanly
end-to-end with transparently flagged `is_demo = true` records.
"""

from __future__ import annotations

import threading
import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any

from apps.api.config import get_settings
from apps.api.schemas.common import MemberRole
from apps.api.schemas.eligibility import (
    CompanyCertification,
    CompanyProject,
    CompanySnapshot,
    TenderRequirementInput,
    TenderSnapshot,
)

DEMO_ORG_ID = "00000000-0000-4000-8000-000000000301"
DEMO_COMPANY_ID = "00000000-0000-4000-8000-000000000401"
DEMO_TENDER_IT_ID = "00000000-0000-4000-8000-000000000201"
DEMO_TENDER_PMU_ID = "00000000-0000-4000-8000-000000000202"
DEMO_TENDER_CYBER_ID = "00000000-0000-4000-8000-000000000203"
DEMO_TENDER_DPR_ID = "00000000-0000-4000-8000-000000000204"
DEMO_TENDER_ERP_ID = "00000000-0000-4000-8000-000000000205"


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


def _future_iso(days: int) -> str:
    return (datetime.now(UTC) + timedelta(days=days)).replace(microsecond=0).isoformat()


def _past_iso(days: int) -> str:
    return (datetime.now(UTC) - timedelta(days=days)).replace(microsecond=0).isoformat()


DEFAULT_PLANS: list[dict[str, Any]] = [
    {
        "code": "free",
        "name": "Free",
        "currency_code": "INR",
        "monthly_price": 0,
        "annual_price": 0,
        "entitlements": {
            "company_profiles": 1,
            "seats": 1,
            "saved_tenders": 5,
            "ai_analyses_per_month": 0,
            "email_digest": False,
            "amendment_alerts": False,
        },
    },
    {
        "code": "starter",
        "name": "Starter",
        "currency_code": "INR",
        "monthly_price": 999,
        "annual_price": 9999,
        "entitlements": {
            "company_profiles": 1,
            "seats": 1,
            "saved_tenders": 50,
            "ai_analyses_per_month": 10,
            "email_digest": True,
            "amendment_alerts": False,
        },
    },
    {
        "code": "professional",
        "name": "Professional",
        "currency_code": "INR",
        "monthly_price": 2499,
        "annual_price": 24999,
        "recommended": True,
        "entitlements": {
            "company_profiles": 2,
            "seats": 2,
            "saved_tenders": 250,
            "ai_analyses_per_month": 60,
            "email_digest": True,
            "amendment_alerts": True,
            "eligibility_engine": True,
            "bid_checklist": True,
        },
    },
    {
        "code": "team",
        "name": "Team",
        "currency_code": "INR",
        "monthly_price": 4999,
        "annual_price": 49999,
        "entitlements": {
            "company_profiles": 10,
            "seats": 10,
            "saved_tenders": 1000,
            "ai_analyses_per_month": 200,
            "email_digest": True,
            "amendment_alerts": True,
            "eligibility_engine": True,
            "bid_checklist": True,
            "exports": True,
        },
    },
]


class AppStore:
    """Thread-safe in-memory state container mirroring BidSutra PostgreSQL tables."""

    def __init__(self, *, load_demo_data: bool = True) -> None:
        self.lock = threading.RLock()
        self.storage_mode = "in_memory_demo"
        self.users: dict[str, dict[str, Any]] = {}
        self.organisations: dict[str, dict[str, Any]] = {}
        self.memberships: dict[tuple[str, str], dict[str, Any]] = {}
        self.companies: dict[str, dict[str, Any]] = {}
        self.experiences: dict[str, dict[str, Any]] = {}
        self.certifications: dict[str, dict[str, Any]] = {}
        self.company_documents: dict[str, dict[str, Any]] = {}
        self.tenders: dict[str, dict[str, Any]] = {}
        self.tender_requirements: dict[str, list[dict[str, Any]]] = {}
        self.tender_events: dict[str, list[dict[str, Any]]] = {}
        self.assessments: dict[str, dict[str, Any]] = {}
        self.saved_tenders: dict[str, dict[str, Any]] = {}
        self.checklist_items: dict[str, list[dict[str, Any]]] = {}
        self.saved_searches: dict[str, dict[str, Any]] = {}
        self.subscriptions: dict[str, dict[str, Any]] = {}
        self.audit_logs: list[dict[str, Any]] = []
        self.plans: dict[str, dict[str, Any]] = {p["code"]: p for p in DEFAULT_PLANS}
        self.data_sources: dict[str, dict[str, Any]] = {
            "cppp": {
                "code": "cppp",
                "name": "Central Public Procurement Portal (CPPP / eProcure)",
                "official_url": "https://eprocure.gov.in",
                "country_code": "IN",
                "region_code": "IN-CENTRAL",
                "compliance_status": "pending_review",
                "redistribution_status": "unknown",
                "docs_download_allowed": False,
                "is_enabled": False,
                "last_run_at": None,
                "last_run_status": None,
                "consecutive_failures": 0,
            },
            "maharashtra": {
                "code": "maharashtra",
                "name": "Maharashtra eTendering Portal",
                "official_url": "https://mahatenders.gov.in",
                "country_code": "IN",
                "region_code": "IN-MH",
                "compliance_status": "pending_review",
                "redistribution_status": "unknown",
                "docs_download_allowed": False,
                "is_enabled": False,
                "last_run_at": None,
                "last_run_status": None,
                "consecutive_failures": 0,
            },
        }
        self.ingestion_runs: list[dict[str, Any]] = []
        self.canonical_groups: dict[str, dict[str, Any]] = {}
        self.tender_sources: dict[tuple[str, str], dict[str, Any]] = {}
        self.tender_documents: dict[str, list[dict[str, Any]]] = {}
        self.extractions: dict[str, dict[str, Any]] = {}
        self.extraction_cache: dict[str, dict[str, Any]] = {}
        self.notifications: dict[str, dict[str, Any]] = {}
        self.notification_dedup_keys: set[str] = set()
        self.notification_prefs: dict[str, dict[str, Any]] = {}
        self.billing_webhook_events: dict[str, dict[str, Any]] = {}
        self.usage_events: list[dict[str, Any]] = []

        if load_demo_data:
            self._seed_demo_data()

    def _seed_demo_data(self) -> None:
        # Demo tenders — clearly labelled is_demo=True and verification_status="demo".
        demo_tenders = [
            {
                "id": DEMO_TENDER_IT_ID,
                "title": "[DEMO] IT System Development and 24-Month Maintenance",
                "reference_no": "DEMO/MH/IT/2026/001",
                "buyer_name": "Example State IT Department (DEMO)",
                "source_code": "maharashtra",
                "official_url": "https://mahatenders.gov.in",
                "description": (
                    "Illustrative sample RFP for end-to-end citizen portal development, "
                    "cloud deployment, API integration, and 24 months of AMC support."
                ),
                "sector": "it_software",
                "procurement_type": "services",
                "country_code": "IN",
                "region_code": "IN-MH",
                "currency_code": "INR",
                "estimated_value": 25_000_000.0,
                "emd_amount": 500_000.0,
                "tender_fee": 5_000.0,
                "published_at": _past_iso(5),
                "pre_bid_at": _future_iso(6),
                "submission_deadline_at": _future_iso(18),
                "status": "active",
                "quality_score": 0,
                "verification_status": "demo",
                "last_verified_at": None,
                "is_demo": True,
                "requirements": [
                    {
                        "id": "req-it-turnover",
                        "taxonomy_code": "fin.avg_annual_turnover",
                        "title": "Average annual turnover >= ₹5 Cr (last 3 FY)",
                        "is_mandatory": True,
                        "operator": "gte",
                        "expected_numeric": 50_000_000.0,
                        "expected_unit": "INR",
                        "metric_type": "average_annual",
                        "period_years": 3,
                        "clause_ref": "Clause 4.2(a)",
                        "evidence_page": 18,
                        "verbatim_text": (
                            "[DEMO] Bidder should have average annual turnover of at least "
                            "INR 5.00 Crore over the last three financial years."
                        ),
                        "needs_review": False,
                    },
                    {
                        "id": "req-it-projects",
                        "taxonomy_code": "exp.similar_projects_count",
                        "title": "3 similar government software projects",
                        "is_mandatory": True,
                        "operator": "gte",
                        "expected_numeric": 3.0,
                        "expected_unit": "count",
                        "expected_text": "IT system development",
                        "clause_ref": "Clause 4.3",
                        "evidence_page": 21,
                        "verbatim_text": (
                            "[DEMO] Completed at least 3 similar IT system projects for "
                            "government or PSU clients during the last 5 years."
                        ),
                        "needs_review": True,
                    },
                    {
                        "id": "req-it-iso",
                        "taxonomy_code": "tech.iso_27001",
                        "title": "Valid ISO 27001 certification",
                        "is_mandatory": True,
                        "operator": "exists",
                        "expected_text": "ISO_27001",
                        "clause_ref": "Clause 4.5",
                        "evidence_page": 22,
                        "verbatim_text": (
                            "[DEMO] Bidder must hold valid ISO/IEC 27001 certification "
                            "on the date of bid submission."
                        ),
                        "needs_review": False,
                    },
                    {
                        "id": "req-it-gst",
                        "taxonomy_code": "leg.gst",
                        "title": "Valid GST registration",
                        "is_mandatory": True,
                        "operator": "bool_true",
                        "clause_ref": "Clause 3.1",
                        "evidence_page": 12,
                        "verbatim_text": "[DEMO] Copy of valid GST registration certificate.",
                        "needs_review": False,
                    },
                    {
                        "id": "req-it-geo",
                        "taxonomy_code": "geo.state_office",
                        "title": "Registered or branch office in Maharashtra",
                        "is_mandatory": False,
                        "operator": "exists",
                        "expected_text": "IN-MH",
                        "clause_ref": "Clause 4.8",
                        "evidence_page": 23,
                        "verbatim_text": "[DEMO] Presence in Maharashtra or undertaking post-award.",
                        "needs_review": False,
                    },
                ],
                "events": [
                    {
                        "id": "evt-it-1",
                        "event_type": "deadline_change",
                        "field_name": "submission_deadline_at",
                        "old_value": _future_iso(11),
                        "new_value": _future_iso(18),
                        "source_page": 1,
                        "summary": "[DEMO Corrigendum #1] Submission deadline extended by 7 days.",
                        "detected_at": _past_iso(1),
                    },
                    {
                        "id": "evt-it-2",
                        "event_type": "emd_change",
                        "field_name": "emd_amount",
                        "old_value": 500_000.0,
                        "new_value": 300_000.0,
                        "source_page": 2,
                        "summary": "[DEMO Corrigendum #1] Illustrative EMD revision note.",
                        "detected_at": _past_iso(1),
                    },
                ],
            },
            {
                "id": DEMO_TENDER_PMU_ID,
                "title": "[DEMO] Project Management Unit (PMU) Advisory Services",
                "reference_no": "DEMO/CPPP/PMU/2026/002",
                "buyer_name": "Example Central Mission Directorate (DEMO)",
                "source_code": "cppp",
                "official_url": "https://eprocure.gov.in",
                "description": (
                    "Illustrative consultancy RFP for a 6-member PMU supporting digital "
                    "governance rollout, MIS monitoring, and stakeholder reporting."
                ),
                "sector": "consultancy",
                "procurement_type": "consultancy",
                "country_code": "IN",
                "region_code": "IN-CENTRAL",
                "currency_code": "INR",
                "estimated_value": 18_000_000.0,
                "emd_amount": None,
                "tender_fee": None,
                "published_at": _past_iso(3),
                "pre_bid_at": _future_iso(8),
                "submission_deadline_at": _future_iso(14),
                "status": "active",
                "quality_score": 0,
                "verification_status": "demo",
                "last_verified_at": None,
                "is_demo": True,
                "requirements": [
                    {
                        "id": "req-pmu-turnover",
                        "taxonomy_code": "fin.consultancy_turnover",
                        "title": "Consultancy turnover >= ₹3 Cr",
                        "is_mandatory": True,
                        "operator": "gte",
                        "expected_numeric": 30_000_000.0,
                        "expected_unit": "INR",
                        "clause_ref": "ITC 5.1",
                        "evidence_page": 14,
                        "verbatim_text": (
                            "[DEMO] Average annual turnover specifically from consultancy "
                            "services must be at least INR 3.00 Crore."
                        ),
                        "needs_review": False,
                    },
                    {
                        "id": "req-pmu-experts",
                        "taxonomy_code": "hr.key_experts",
                        "title": "6 named key experts with CVs",
                        "is_mandatory": True,
                        "operator": "review",
                        "clause_ref": "TOR 7.2",
                        "evidence_page": 29,
                        "verbatim_text": "[DEMO] Team Leader, MIS Lead, and 4 domain analysts.",
                        "needs_review": True,
                    },
                ],
                "events": [],
            },
            {
                "id": DEMO_TENDER_CYBER_ID,
                "title": "[DEMO] Cloud Security Audit & SOC Monitoring Services",
                "reference_no": "DEMO/MH/CYB/2026/003",
                "buyer_name": "Example Municipal Corporation (DEMO)",
                "source_code": "maharashtra",
                "official_url": "https://mahatenders.gov.in",
                "description": (
                    "Illustrative RFP for VAPT, ISO 27001 readiness, and continuous "
                    "SOC monitoring for municipal smart-city infrastructure."
                ),
                "sector": "it_software",
                "procurement_type": "services",
                "country_code": "IN",
                "region_code": "IN-MH",
                "currency_code": "INR",
                "estimated_value": 12_000_000.0,
                "emd_amount": 240_000.0,
                "tender_fee": 2_500.0,
                "published_at": _past_iso(2),
                "pre_bid_at": _future_iso(4),
                "submission_deadline_at": _future_iso(10),
                "status": "active",
                "quality_score": 0,
                "verification_status": "demo",
                "last_verified_at": None,
                "is_demo": True,
                "requirements": [
                    {
                        "id": "req-cyb-turnover",
                        "taxonomy_code": "fin.avg_annual_turnover",
                        "title": "Average annual turnover >= ₹15 Cr",
                        "is_mandatory": True,
                        "operator": "gte",
                        "expected_numeric": 150_000_000.0,
                        "expected_unit": "INR",
                        "metric_type": "average_annual",
                        "clause_ref": "PQ 2.1",
                        "evidence_page": 9,
                        "verbatim_text": (
                            "[DEMO] High-threshold turnover clause designed to illustrate "
                            "hard-gate FAIL overriding a high sector alignment score."
                        ),
                        "needs_review": False,
                    },
                    {
                        "id": "req-cyb-iso",
                        "taxonomy_code": "tech.iso_9001",
                        "title": "ISO 9001 certification",
                        "is_mandatory": True,
                        "operator": "exists",
                        "expected_text": "ISO_9001",
                        "clause_ref": "PQ 2.4",
                        "evidence_page": 10,
                        "verbatim_text": "[DEMO] Valid ISO 9001 certificate required.",
                        "needs_review": False,
                    },
                    {
                        "id": "req-cyb-geo",
                        "taxonomy_code": "geo.state_office",
                        "title": "Office in Maharashtra",
                        "is_mandatory": False,
                        "expected_text": "IN-MH",
                        "clause_ref": "PQ 2.6",
                        "evidence_page": 11,
                        "verbatim_text": "[DEMO] Office in Maharashtra preferred.",
                        "needs_review": False,
                    },
                ],
                "events": [],
            },
            {
                "id": DEMO_TENDER_DPR_ID,
                "title": "[DEMO] Detailed Project Report (DPR) for Digital Land Records",
                "reference_no": "DEMO/MH/DPR/2026/004",
                "buyer_name": "Example Revenue Modernization Cell (DEMO)",
                "source_code": "maharashtra",
                "official_url": "https://mahatenders.gov.in",
                "description": (
                    "Illustrative consultancy tender for preparation of DPR, RFP drafting, "
                    "and bid-process management."
                ),
                "sector": "consultancy",
                "procurement_type": "consultancy",
                "country_code": "IN",
                "region_code": "IN-MH",
                "currency_code": "INR",
                "estimated_value": 9_500_000.0,
                "emd_amount": 150_000.0,
                "tender_fee": 3_000.0,
                "published_at": _past_iso(6),
                "pre_bid_at": _future_iso(2),
                "submission_deadline_at": _future_iso(6),
                "status": "active",
                "quality_score": 0,
                "verification_status": "demo",
                "last_verified_at": None,
                "is_demo": True,
                "requirements": [
                    {
                        "id": "req-dpr-years",
                        "taxonomy_code": "exp.years_operation",
                        "title": "Minimum 5 years in operation",
                        "is_mandatory": True,
                        "operator": "gte",
                        "expected_numeric": 5.0,
                        "expected_unit": "years",
                        "clause_ref": "Clause 3.2",
                        "evidence_page": 7,
                        "verbatim_text": "[DEMO] Minimum 5 years since incorporation.",
                        "needs_review": False,
                    },
                    {
                        "id": "req-dpr-gst",
                        "taxonomy_code": "leg.gst",
                        "title": "Valid GST registration",
                        "is_mandatory": True,
                        "operator": "bool_true",
                        "clause_ref": "Clause 3.3",
                        "evidence_page": 7,
                        "verbatim_text": "[DEMO] Valid GST certificate.",
                        "needs_review": False,
                    },
                ],
                "events": [],
            },
            {
                "id": DEMO_TENDER_ERP_ID,
                "title": "[DEMO] ERP Modernization & API Integration Platform",
                "reference_no": "DEMO/CPPP/ERP/2026/005",
                "buyer_name": "Example Central PSU (DEMO)",
                "source_code": "cppp",
                "official_url": "https://eprocure.gov.in",
                "description": (
                    "Illustrative central government ERP upgrade covering finance, "
                    "procurement, and HR modules with REST API gateways."
                ),
                "sector": "it_software",
                "procurement_type": "services",
                "country_code": "IN",
                "region_code": "IN-CENTRAL",
                "currency_code": "INR",
                "estimated_value": 42_000_000.0,
                "emd_amount": 800_000.0,
                "tender_fee": 10_000.0,
                "published_at": _past_iso(1),
                "pre_bid_at": _future_iso(10),
                "submission_deadline_at": _future_iso(28),
                "status": "active",
                "quality_score": 0,
                "verification_status": "demo",
                "last_verified_at": None,
                "is_demo": True,
                "requirements": [
                    {
                        "id": "req-erp-turnover",
                        "taxonomy_code": "fin.avg_annual_turnover",
                        "title": "Average annual turnover >= ₹5 Cr",
                        "is_mandatory": True,
                        "operator": "gte",
                        "expected_numeric": 50_000_000.0,
                        "expected_unit": "INR",
                        "clause_ref": "Section III 1.1",
                        "evidence_page": 15,
                        "verbatim_text": "[DEMO] Average annual turnover of INR 5 Crore.",
                        "needs_review": False,
                    },
                    {
                        "id": "req-erp-cmmi",
                        "taxonomy_code": "tech.cmmi",
                        "title": "CMMI Level 3 or higher",
                        "is_mandatory": True,
                        "operator": "exists",
                        "expected_text": "CMMI",
                        "clause_ref": "Section III 1.4",
                        "evidence_page": 16,
                        "verbatim_text": "[DEMO] Valid CMMI Level 3 certificate.",
                        "needs_review": False,
                    },
                ],
                "events": [],
            },
        ]

        for raw in demo_tenders:
            t_id = raw["id"]
            reqs = raw.pop("requirements")
            evts = raw.pop("events")
            self.tenders[t_id] = raw
            self.tender_requirements[t_id] = reqs
            self.tender_events[t_id] = evts

        # Demo organisation/company profile (used only as an illustrative template or if explicitly accessed)
        self.organisations[DEMO_ORG_ID] = {
            "id": DEMO_ORG_ID,
            "name": "ABC Technology Solutions Pvt Ltd (DEMO)",
            "gstin": "27AAACA0000A1Z5",
            "pan": "AAACA0000A",
            "country_code": "IN",
            "state_code": "IN-MH",
            "billing_email": "demo@example.invalid",
            "status": "active",
            "is_demo": True,
            "created_at": _now_iso(),
        }
        self.subscriptions[DEMO_ORG_ID] = {
            "organisation_id": DEMO_ORG_ID,
            "plan_code": "professional",
            "billing_cycle": "annual",
            "status": "trialing",
            "is_founding_member": False,
            "current_period_start": _now_iso(),
            "current_period_end": _future_iso(14),
        }
        self.companies[DEMO_COMPANY_ID] = {
            "id": DEMO_COMPANY_ID,
            "organisation_id": DEMO_ORG_ID,
            "legal_name": "ABC Technology Solutions Pvt Ltd (DEMO)",
            "primary_sector": "it_software",
            "sectors": ["it_software", "consultancy"],
            "country_code": "IN",
            "state_code": "IN-MH",
            "registered_city": "Pune",
            "currency_code": "INR",
            "annual_turnover": 80_000_000.0,
            "avg_turnover_3y": 75_000_000.0,
            "consultancy_turnover": None,
            "net_worth": 22_000_000.0,
            "years_experience": 7.0,
            "employee_count": 65,
            "govt_project_count": 4,
            "has_gst": True,
            "has_pan": True,
            "is_incorporation_on_file": True,
            "is_blacklisted": False,
            "is_msme": True,
            "is_dpiit_startup": False,
            "branch_states": ["IN-MH"],
            "capability_summary": "Web platforms, API modernization, cloud AMC, and e-governance MIS.",
            "is_demo": True,
            "created_at": _now_iso(),
        }
        self.experiences["exp-demo-1"] = {
            "id": "exp-demo-1",
            "organisation_id": DEMO_ORG_ID,
            "company_id": DEMO_COMPANY_ID,
            "project_name": "Municipal Grievance Portal (DEMO)",
            "client_name": "Example ULB",
            "is_government": True,
            "sector": "it_software",
            "currency_code": "INR",
            "contract_value": 12_000_000.0,
            "completion_date": "2024-09-30",
            "status": "completed",
        }
        self.certifications["cert-demo-1"] = {
            "id": "cert-demo-1",
            "organisation_id": DEMO_ORG_ID,
            "company_id": DEMO_COMPANY_ID,
            "cert_type": "ISO_9001",
            "cert_number": "DEMO-ISO9001",
            "issuer": "Example Certifier",
            "issued_date": "2024-01-10",
            "expiry_date": "2028-01-09",
        }
        self.certifications["cert-demo-2"] = {
            "id": "cert-demo-2",
            "organisation_id": DEMO_ORG_ID,
            "company_id": DEMO_COMPANY_ID,
            "cert_type": "ISO_27001",
            "cert_number": "DEMO-ISO27001",
            "issuer": "Example Certifier",
            "issued_date": "2024-01-10",
            "expiry_date": (date.today() + timedelta(days=14)).isoformat(),
        }

    def new_id(self) -> str:
        return str(uuid.uuid4())

    def log_audit(
        self,
        *,
        organisation_id: str | None,
        actor_user_id: str | None,
        action: str,
        resource_type: str,
        resource_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        with self.lock:
            self.audit_logs.append(
                {
                    "id": self.new_id(),
                    "organisation_id": organisation_id,
                    "actor_user_id": actor_user_id,
                    "action": action,
                    "resource_type": resource_type,
                    "resource_id": resource_id,
                    "metadata": metadata or {},
                    "created_at": _now_iso(),
                }
            )

    def get_plan_for_org(self, org_id: str) -> dict[str, Any]:
        sub = self.subscriptions.get(org_id)
        code = sub["plan_code"] if sub else "free"
        return self.plans.get(code, self.plans["free"])

    def get_user_memberships(self, user_id: str) -> list[dict[str, Any]]:
        with self.lock:
            rows = []
            for (org_id, uid), mem in self.memberships.items():
                if uid == user_id:
                    org = self.organisations.get(org_id)
                    rows.append(
                        {
                            "organisation_id": org_id,
                            "organisation_name": org["name"] if org else "",
                            "role": mem["role"],
                        }
                    )
            return rows

    def bootstrap_user_org(
        self,
        *,
        user_id: str,
        email: str | None,
        full_name: str,
        organisation_name: str | None = None,
        state_code: str | None = None,
    ) -> dict[str, Any]:
        with self.lock:
            user = self.users.get(user_id)
            if not user:
                user = {
                    "id": user_id,
                    "email": email or f"{user_id}@unknown.local",
                    "full_name": full_name,
                    "preferred_language": "en",
                    "is_platform_admin": False,
                    "created_at": _now_iso(),
                }
                self.users[user_id] = user
            else:
                user["full_name"] = full_name
                if email:
                    user["email"] = email

            existing = self.get_user_memberships(user_id)
            if not existing:
                org_id = self.new_id()
                self.organisations[org_id] = {
                    "id": org_id,
                    "name": organisation_name or f"{full_name}'s Organisation",
                    "gstin": None,
                    "pan": None,
                    "country_code": "IN",
                    "state_code": state_code,
                    "billing_email": user["email"],
                    "status": "active",
                    "is_demo": False,
                    "created_at": _now_iso(),
                }
                self.memberships[(org_id, user_id)] = {
                    "organisation_id": org_id,
                    "user_id": user_id,
                    "role": MemberRole.OWNER,
                    "created_at": _now_iso(),
                }
                self.subscriptions[org_id] = {
                    "organisation_id": org_id,
                    "plan_code": "free",
                    "billing_cycle": "monthly",
                    "status": "active",
                    "is_founding_member": False,
                    "current_period_start": _now_iso(),
                    "current_period_end": None,
                }
                self.log_audit(
                    organisation_id=org_id,
                    actor_user_id=user_id,
                    action="org.bootstrapped",
                    resource_type="organisation",
                    resource_id=org_id,
                )
            return {
                "user": user,
                "memberships": self.get_user_memberships(user_id),
            }

    def build_company_snapshot(self, company_id: str, org_id: str) -> CompanySnapshot | None:
        with self.lock:
            row = self.companies.get(company_id)
            if not row or row["organisation_id"] != org_id:
                return None
            exps = [
                CompanyProject(
                    project_name=e["project_name"],
                    sector=e["sector"],
                    is_government=e["is_government"],
                    contract_value=e.get("contract_value"),
                    completion_date=(
                        date.fromisoformat(e["completion_date"])
                        if e.get("completion_date")
                        else None
                    ),
                    status=e.get("status", "completed"),
                )
                for e in self.experiences.values()
                if e["company_id"] == company_id and e["organisation_id"] == org_id
            ]
            certs = [
                CompanyCertification(
                    cert_type=c["cert_type"],
                    expiry_date=(
                        date.fromisoformat(c["expiry_date"]) if c.get("expiry_date") else None
                    ),
                    verified=bool(c.get("verified_status") == "verified"),
                )
                for c in self.certifications.values()
                if c["company_id"] == company_id and c["organisation_id"] == org_id
            ]
            return CompanySnapshot(
                company_id=row["id"],
                legal_name=row["legal_name"],
                primary_sector=row["primary_sector"],
                sectors=row.get("sectors", []),
                state_code=row.get("state_code"),
                branch_states=row.get("branch_states", []),
                currency_code=row.get("currency_code", "INR"),
                annual_turnover=row.get("annual_turnover"),
                avg_turnover_3y=row.get("avg_turnover_3y"),
                consultancy_turnover=row.get("consultancy_turnover"),
                net_worth=row.get("net_worth"),
                years_experience=row.get("years_experience"),
                employee_count=row.get("employee_count"),
                govt_project_count=row.get("govt_project_count", 0),
                has_gst=row.get("has_gst"),
                has_pan=row.get("has_pan"),
                is_incorporation_on_file=row.get("is_incorporation_on_file"),
                is_blacklisted=row.get("is_blacklisted"),
                certifications=certs,
                projects=exps,
            )

    def build_tender_snapshot(self, tender_id: str) -> TenderSnapshot | None:
        with self.lock:
            row = self.tenders.get(tender_id)
            if not row:
                return None
            reqs = [
                TenderRequirementInput(
                    requirement_id=r["id"],
                    taxonomy_code=r["taxonomy_code"],
                    title=r["title"],
                    is_mandatory=r.get("is_mandatory", True),
                    operator=r.get("operator"),
                    expected_numeric=r.get("expected_numeric"),
                    expected_unit=r.get("expected_unit"),
                    expected_text=r.get("expected_text"),
                    metric_type=r.get("metric_type"),
                    period_years=r.get("period_years"),
                    evidence_page=r.get("evidence_page"),
                    clause_ref=r.get("clause_ref"),
                    needs_review=r.get("needs_review", False),
                )
                for r in self.tender_requirements.get(tender_id, [])
            ]
            dl_raw = row.get("submission_deadline_at")
            dl_date = datetime.fromisoformat(dl_raw).date() if dl_raw else None
            return TenderSnapshot(
                tender_id=row["id"],
                title=row["title"],
                sector=row.get("sector"),
                region_code=row.get("region_code"),
                currency_code=row.get("currency_code", "INR"),
                submission_deadline_date=dl_date,
                requirements=reqs,
            )


_GLOBAL_STORE: AppStore | None = None
_STORE_LOCK = threading.Lock()


def get_store() -> AppStore:
    global _GLOBAL_STORE
    if _GLOBAL_STORE is None:
        with _STORE_LOCK:
            if _GLOBAL_STORE is None:
                _GLOBAL_STORE = AppStore(load_demo_data=get_settings().enable_demo_data)
    return _GLOBAL_STORE


def reset_store_for_tests(*, load_demo_data: bool = True) -> AppStore:
    """Replace global store cleanly during automated tests."""
    global _GLOBAL_STORE
    with _STORE_LOCK:
        _GLOBAL_STORE = AppStore(load_demo_data=load_demo_data)
    return _GLOBAL_STORE
