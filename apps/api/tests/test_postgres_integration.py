"""Live PostgreSQL 16 + pgvector integration tests for PostgresRepository (Milestone 7).

Automatically runs whenever DATABASE_URL is set (local Docker Compose or GitHub Actions CI).
"""

from __future__ import annotations

import os
import uuid

import pytest

from apps.api.schemas.common import AssessmentDecision
from apps.api.services.eligibility_engine import assess_tender

DATABASE_URL = os.getenv("DATABASE_URL", "")
DEMO_TENDER_IT_ID = "00000000-0000-4000-8000-000000000201"

pytestmark = pytest.mark.skipif(
    not DATABASE_URL,
    reason="Set DATABASE_URL to run live PostgreSQL integration tests.",
)


def test_postgres_repository_end_to_end() -> None:
    from apps.api.services.postgres_store import PostgresRepository

    repo = PostgresRepository(DATABASE_URL)
    ping = repo.ping()
    assert ping["ok"] is True
    assert ping["table_count"] == 30

    uid_a = str(uuid.uuid4())
    uid_b = str(uuid.uuid4())
    boot_a = repo.bootstrap_user_org(
        user_id=uid_a,
        email=f"{uid_a[:8]}@orga.test",
        full_name="Alice PG",
        organisation_name="PG Org A",
        state_code="IN-MH",
    )
    boot_b = repo.bootstrap_user_org(
        user_id=uid_b,
        email=f"{uid_b[:8]}@orgb.test",
        full_name="Bob PG",
        organisation_name="PG Org B",
        state_code="IN-DL",
    )
    org_a = boot_a["memberships"][0]["organisation_id"]
    org_b = boot_b["memberships"][0]["organisation_id"]

    # Create company in Org A and verify Org B cannot see it
    comp_a = repo.create_company(
        organisation_id=org_a,
        actor_user_id=uid_a,
        data={
            "legal_name": "PG Tech Solutions Pvt Ltd",
            "primary_sector": "it_software",
            "sectors": ["it_software"],
            "state_code": "IN-MH",
            "avg_turnover_3y": 75_000_000,
            "annual_turnover": 80_000_000,
            "years_experience": 7,
            "has_gst": True,
            "branch_states": ["IN-MH"],
        },
    )
    assert len(repo.list_companies(org_a)) == 1
    assert len(repo.list_companies(org_b)) == 0
    assert repo.build_company_snapshot(comp_a["id"], org_b) is None

    # Real PostgreSQL tsvector Full-Text Search
    fts_hits = repo.search_tenders(q="PMU advisory", include_demo=True)
    assert fts_hits["total"] >= 1
    assert any("PMU" in item["title"] for item in fts_hits["items"])
    assert repo.search_tenders(include_demo=False)["total"] == 0

    # Snapshot feeds directly into deterministic eligibility engine
    comp_snap = repo.build_company_snapshot(comp_a["id"], org_a)
    tender_snap = repo.build_tender_snapshot(DEMO_TENDER_IT_ID)
    assert comp_snap is not None and tender_snap is not None
    assessment = assess_tender(comp_snap, tender_snap)
    assert assessment.decision in {
        AssessmentDecision.HUMAN_REVIEW_REQUIRED,
        AssessmentDecision.POTENTIAL_MATCH,
    }

    # Transactional save + checklist generation
    saved = repo.save_tender_with_checklist(
        organisation_id=org_a,
        tender_id=DEMO_TENDER_IT_ID,
        company_id=comp_a["id"],
        saved_by=uid_a,
    )
    assert len(saved["checklist_items"]) == 3

    # Idempotent DB-level webhook event tracking
    evt_id = f"evt_pg_{uuid.uuid4().hex[:12]}"
    assert (
        repo.record_webhook_event_idempotent(
            provider="razorpay",
            provider_event_id=evt_id,
            event_type="subscription.activated",
            payload={"event": "subscription.activated"},
        )
        is True
    )
    assert (
        repo.record_webhook_event_idempotent(
            provider="razorpay",
            provider_event_id=evt_id,
            event_type="subscription.activated",
            payload={"event": "subscription.activated"},
        )
        is False
    )
