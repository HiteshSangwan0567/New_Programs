"""Tests for Milestone 3 dedup, data quality scoring, ingestion pipeline, and admin routes."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from fastapi import HTTPException

from apps.api.middleware.auth import AuthenticatedUser
from apps.api.routers import admin, tenders
from apps.api.services.data_quality import QualityInput, compute_quality_score
from apps.api.services.dedup import (
    DedupCandidate,
    compute_canonical_key,
    evaluate_duplicate_match,
    normalise_buyer_name,
    normalise_reference_no,
)
from apps.api.services.store import reset_store_for_tests
from connectors.common.fixture_adapter import FixtureConnector
from workers.ingestion.pipeline import run_ingestion


def test_normalisation_and_canonical_key() -> None:
    assert normalise_reference_no(" maha / it - 2026 / 01 ") == "MAHA/IT2026/01"
    assert normalise_buyer_name("Govt. Dept. of IT Corp. Ltd.") == (
        "government department of it corporation limited"
    )
    k1 = compute_canonical_key(
        normalised_ref="REF/01",
        normalised_buyer="example dept",
        pub_year=2026,
        fallback_source_key="cppp:1",
    )
    k2 = compute_canonical_key(
        normalised_ref="REF/01",
        normalised_buyer="example dept",
        pub_year=2026,
        fallback_source_key="maharashtra:99",
    )
    assert k1 == k2


def test_dedup_tiers_and_no_blind_title_merge() -> None:
    base_dl = datetime(2027, 1, 20, tzinfo=UTC)
    existing = [
        DedupCandidate(
            tender_id="t-1",
            title="Design and Implementation of Citizen Grievance Portal",
            normalised_ref_no="MH/IT/2026/10",
            normalised_buyer="state it department",
            pub_year=2026,
            submission_deadline_at=base_dl,
            doc_sha256="abc123",
            canonical_group_id="grp-1",
        )
    ]

    # Tier 1: exact doc hash + buyer -> auto_group 1.00
    t1 = evaluate_duplicate_match(
        DedupCandidate(
            tender_id="t-2",
            title="Different phrasing",
            normalised_ref_no="OTHER",
            normalised_buyer="state it department",
            pub_year=2026,
            submission_deadline_at=None,
            doc_sha256="abc123",
        ),
        existing,
    )
    assert t1.auto_group is True
    assert t1.confidence == 1.0
    assert t1.match_method == "doc_sha256"

    # Tier 2: ref + buyer + year -> auto_group 0.95
    t2 = evaluate_duplicate_match(
        DedupCandidate(
            tender_id="t-3",
            title="Short title",
            normalised_ref_no="MH/IT/2026/10",
            normalised_buyer="state it department",
            pub_year=2026,
            submission_deadline_at=None,
        ),
        existing,
    )
    assert t2.auto_group is True
    assert t2.confidence == 0.95
    assert t2.match_method == "ref_buyer_year"

    # Tier 3: ref + close deadline, different buyer spelling -> admin review 0.75
    t3 = evaluate_duplicate_match(
        DedupCandidate(
            tender_id="t-4",
            title="Another phrasing",
            normalised_ref_no="MH/IT/2026/10",
            normalised_buyer="different agency label",
            pub_year=2026,
            submission_deadline_at=base_dl + timedelta(days=3),
        ),
        existing,
    )
    assert t3.auto_group is False
    assert t3.needs_admin_review is True
    assert t3.match_method == "ref_closing"

    # Tier 4: title similarity ONLY -> NEVER auto-merge
    t4 = evaluate_duplicate_match(
        DedupCandidate(
            tender_id="t-5",
            title="Design and Implementation of Citizen Grievance Portal Phase",
            normalised_ref_no="UNRELATED/999",
            normalised_buyer="other department",
            pub_year=2026,
            submission_deadline_at=base_dl + timedelta(days=60),
        ),
        existing,
    )
    assert t4.auto_group is False
    assert t4.needs_admin_review is True
    assert t4.match_method == "title_similarity"


def test_quality_score_missing_deadline_cap_and_verified_gate() -> None:
    now = datetime(2026, 12, 28, 12, 0, tzinfo=UTC)
    full = compute_quality_score(
        QualityInput(
            source_authenticity="official",
            has_title=True,
            has_buyer=True,
            has_ref_no=True,
            has_sector=True,
            has_procurement_type=True,
            has_region_code=True,
            has_estimated_value=True,
            doc_availability="stored_hashed",
            submission_deadline_at=now + timedelta(days=15),
            last_verified_at=now - timedelta(hours=2),
            duplicate_state="unique_or_high_conf",
        ),
        now=now,
    )
    assert full.score == 100
    assert full.verification_status == "verified"

    missing_dl = compute_quality_score(
        QualityInput(
            source_authenticity="official",
            has_title=True,
            has_buyer=True,
            has_ref_no=True,
            has_sector=True,
            has_procurement_type=True,
            has_region_code=True,
            has_estimated_value=True,
            doc_availability="stored_hashed",
            submission_deadline_at=None,
            last_verified_at=now - timedelta(hours=1),
            duplicate_state="unique_or_high_conf",
        ),
        now=now,
    )
    assert missing_dl.score <= 65
    assert missing_dl.verification_status != "verified"


def test_ingestion_refuses_disabled_source_and_is_idempotent() -> None:
    store = reset_store_for_tests(load_demo_data=False)
    sample_records = [
        {
            "source_tender_id": "SRC-101",
            "title": "Development of MIS Dashboard for Smart Mobility",
            "reference_no": "MH/MOB/2026/101",
            "buyer_name": "Maharashtra Transport Dept",
            "region_code": "IN-MH",
            "sector": "it_software",
            "procurement_type": "services",
            "estimated_value": 15_000_000,
            "published_at": "2026-12-20T10:00:00+05:30",
            "submission_deadline_at": "2027-01-20T17:00:00+05:30",
            "doc_sha256": "deadbeef1234",
        }
    ]
    conn = FixtureConnector(
        source_code="maharashtra",
        official_url="https://mahatenders.gov.in",
        records=sample_records,
        enabled=True,
        compliance_approved=True,
    )

    # Disabled in store -> skipped_disabled
    skipped = run_ingestion(store, conn)
    assert skipped["status"] == "skipped_disabled"
    assert len(store.tenders) == 0

    # Approve source in test store and run twice -> insert once, unchanged second time
    store.data_sources["maharashtra"]["compliance_status"] = "approved"
    store.data_sources["maharashtra"]["is_enabled"] = True

    first = run_ingestion(store, conn)
    assert first["status"] == "succeeded"
    assert first["records_inserted"] == 1
    assert first["records_unchanged"] == 0

    second = run_ingestion(store, conn)
    assert second["records_inserted"] == 0
    assert second["records_unchanged"] == 1

    # Update deadline -> records_updated == 1 and deadline_change event emitted
    updated_records = [{**sample_records[0], "submission_deadline_at": "2027-01-27T17:00:00+05:30"}]
    conn_v2 = FixtureConnector(
        source_code="maharashtra",
        official_url="https://mahatenders.gov.in",
        records=updated_records,
        enabled=True,
        compliance_approved=True,
    )
    third = run_ingestion(store, conn_v2)
    assert third["records_updated"] == 1
    only_tid = next(iter(store.tenders))
    assert store.tenders[only_tid]["verification_status"] == "verified"
    assert any(e["event_type"] == "deadline_change" for e in store.tender_events[only_tid])

    # Cross-portal near-title match queues dedup review (never blindly merged)
    store.data_sources["cppp"]["compliance_status"] = "approved"
    store.data_sources["cppp"]["is_enabled"] = True
    cross_conn = FixtureConnector(
        source_code="cppp",
        official_url="https://eprocure.gov.in",
        records=[
            {
                "source_tender_id": "CPPP-901",
                "title": "Development of MIS Dashboard for Smart Mobility Systems",
                "reference_no": "OTHER/CPPP/901",
                "buyer_name": "Another Central Agency",
                "region_code": "IN-CENTRAL",
                "published_at": "2026-12-22T10:00:00+05:30",
                "submission_deadline_at": "2027-02-15T17:00:00+05:30",
            }
        ],
        enabled=True,
        compliance_approved=True,
    )
    run_ingestion(store, cross_conn)
    assert len(store.tenders) == 2
    review_items = [g for g in store.canonical_groups.values() if g["needs_admin_review"]]
    assert len(review_items) == 1

    # Admin resolves dedup review & disabled-trigger guard logs audit
    admin_user = AuthenticatedUser(user_id="admin-1", email="admin@bidsutra.test", is_platform_admin=True)
    grp_id = review_items[0]["id"]
    resolved = admin.resolve_dedup_group(
        grp_id,
        admin.DedupResolveRequest(resolution="split", note="Different buyers and budgets."),
        admin_user,
    )
    assert resolved["needs_admin_review"] is False
    assert resolved["resolution"] == "split"

    # Documents endpoint returns official_url for authenticated users
    docs_res = tenders.get_tender_documents(only_tid, admin_user)
    assert docs_res["official_url"] == "https://mahatenders.gov.in"

    # Triggering a disabled source raises 409 and records audit event
    store.data_sources["cppp"]["is_enabled"] = False
    with pytest.raises(HTTPException) as trig_exc:
        admin.trigger_source_ingestion("cppp", admin_user)
    assert trig_exc.value.status_code == 409
    assert any(a["action"] == "admin.source_trigger_refused" for a in store.audit_logs)
