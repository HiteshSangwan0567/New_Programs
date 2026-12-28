"""End-to-end flow tests for Milestone 2 routers (auth, tenancy, RBAC, search, match, vault)."""

from __future__ import annotations

from datetime import date

import pytest
from fastapi import HTTPException

from apps.api.middleware.auth import AuthenticatedUser, get_tenant_context
from apps.api.routers import auth, companies, intelligence, organisations, tenders
from apps.api.schemas.api import (
    CertificationCreateRequest,
    CompanyCreateRequest,
    DocumentMetadataCreateRequest,
    DocumentUploadUrlRequest,
    EvidenceOverrideRequest,
    ExperienceCreateRequest,
    MatchRunRequest,
    MemberAddRequest,
    SaveTenderRequest,
    UserProfileCreate,
)
from apps.api.schemas.common import AssessmentDecision, MemberRole, RequirementStatus
from apps.api.services.store import (
    DEMO_TENDER_CYBER_ID,
    DEMO_TENDER_IT_ID,
    reset_store_for_tests,
)


def _setup_two_orgs():
    store = reset_store_for_tests(load_demo_data=True)
    alice = AuthenticatedUser(user_id="alice-id", email="alice@a.test")
    bob = AuthenticatedUser(user_id="bob-id", email="bob@b.test")

    alice_boot = auth.bootstrap_profile(
        UserProfileCreate(full_name="Alice", organisation_name="Org A IT", state_code="IN-MH"),
        alice,
    )
    bob_boot = auth.bootstrap_profile(
        UserProfileCreate(full_name="Bob", organisation_name="Org B Consultancy", state_code="IN-DL"),
        bob,
    )
    org_a_id = alice_boot["active_organisation_id"]
    org_b_id = bob_boot["active_organisation_id"]

    ctx_a = get_tenant_context(user=alice, x_organisation_id=org_a_id)
    ctx_b = get_tenant_context(user=bob, x_organisation_id=org_b_id)
    return store, alice, bob, ctx_a, ctx_b


def test_cross_tenant_isolation_and_rbac() -> None:
    store, alice, bob, ctx_a, ctx_b = _setup_two_orgs()

    # Create company profile in Org A
    comp_a = companies.create_company(
        CompanyCreateRequest(
            legal_name="Org A Tech Pvt Ltd",
            primary_sector="it_software",
            sectors=["it_software", "consultancy"],
            state_code="IN-MH",
            annual_turnover=80_000_000,
            avg_turnover_3y=75_000_000,
            years_experience=7,
            employee_count=65,
            has_gst=True,
            has_pan=True,
            is_incorporation_on_file=True,
        ),
        ctx_a,
    )

    # Free plan blocks second company profile in Org A
    with pytest.raises(HTTPException) as cap_exc:
        companies.create_company(
            CompanyCreateRequest(legal_name="Second Co", primary_sector="consultancy"),
            ctx_a,
        )
    assert cap_exc.value.status_code == 402

    # Bob cannot assume Org A context header
    with pytest.raises(HTTPException) as hdr_exc:
        get_tenant_context(user=bob, x_organisation_id=ctx_a.organisation_id)
    assert hdr_exc.value.status_code == 403

    # Bob cannot fetch Org A company profile
    with pytest.raises(HTTPException) as get_exc:
        companies.get_company(comp_a["id"], ctx_b)
    assert get_exc.value.status_code == 404

    # Upgrade Org A to team plan to test member addition & viewer read-only enforcement
    store.subscriptions[ctx_a.organisation_id]["plan_code"] = "team"
    viewer = organisations.add_member(
        ctx_a.organisation_id,
        MemberAddRequest(email="viewer@a.test", role=MemberRole.VIEWER),
        ctx_a,
    )
    ctx_viewer = get_tenant_context(
        user=AuthenticatedUser(user_id=viewer["user_id"], email=viewer["email"]),
        x_organisation_id=ctx_a.organisation_id,
    )
    assert len(companies.list_companies(ctx_viewer)["items"]) == 1
    with pytest.raises(HTTPException) as viewer_exc:
        companies.add_certification(
            comp_a["id"],
            CertificationCreateRequest(cert_type="ISO_9001"),
            ctx_viewer,
        )
    assert viewer_exc.value.status_code == 403

    # Cannot remove last owner
    with pytest.raises(HTTPException) as owner_exc:
        organisations.remove_member(ctx_a.organisation_id, alice.user_id, ctx_a)
    assert owner_exc.value.status_code == 409


def test_vault_path_validation_and_honest_storage_guard() -> None:
    _, _, _, ctx_a, _ = _setup_two_orgs()
    comp_a = companies.create_company(
        CompanyCreateRequest(legal_name="Vault Co", primary_sector="it_software"),
        ctx_a,
    )

    # Storage upload-url fails honestly with 501 when Supabase Storage is unconfigured
    with pytest.raises(HTTPException) as storage_exc:
        companies.create_upload_url(
            comp_a["id"],
            DocumentUploadUrlRequest(
                file_name="GST Certificate.pdf",
                mime_type="application/pdf",
                size_bytes=120_000,
            ),
            ctx_a,
        )
    assert storage_exc.value.status_code == 501

    # Cross-org or traversal storage_path rejected
    with pytest.raises(HTTPException) as bad_path:
        companies.register_document_metadata(
            comp_a["id"],
            DocumentMetadataCreateRequest(
                doc_category="gst",
                title="Evil Doc",
                storage_path=f"other-org/{comp_a['id']}/../secret.pdf",
                mime_type="application/pdf",
                size_bytes=5000,
            ),
            ctx_a,
        )
    assert bad_path.value.status_code == 400

    valid_doc = companies.register_document_metadata(
        comp_a["id"],
        DocumentMetadataCreateRequest(
            doc_category="gst",
            title="GST Certificate",
            storage_path=f"{ctx_a.organisation_id}/{comp_a['id']}/abc-gst.pdf",
            mime_type="application/pdf",
            size_bytes=5000,
        ),
        ctx_a,
    )
    assert valid_doc["organisation_id"] == ctx_a.organisation_id


def test_discovery_phrase_exclusion_and_gating() -> None:
    reset_store_for_tests(load_demo_data=True)
    # Public discovery returns demo IT/Consultancy tenders, gates requirements
    pub = tenders.search_tenders(q='"PMU"', include_demo=True, user=None)
    assert pub["total"] == 1
    assert pub["authenticated"] is False

    excl = tenders.search_tenders(sector="it_software", exclude="ERP", include_demo=True, user=None)
    assert all("ERP" not in item["title"] for item in excl["items"])

    no_demo = tenders.search_tenders(include_demo=False, user=None)
    assert no_demo["total"] == 0

    pub_detail = tenders.get_tender_detail(DEMO_TENDER_IT_ID, user=None)
    assert pub_detail["requirements_gated"] is True
    assert pub_detail["requirements"] == []

    auth_detail = tenders.get_tender_detail(
        DEMO_TENDER_IT_ID,
        user=AuthenticatedUser(user_id="alice-id", email="alice@a.test"),
    )
    assert auth_detail["requirements_gated"] is False
    assert len(auth_detail["requirements"]) == 5


def test_match_override_checklist_and_calendar_flow() -> None:
    store, _, _, ctx_a, _ = _setup_two_orgs()
    comp_a = companies.create_company(
        CompanyCreateRequest(
            legal_name="Org A Tech",
            primary_sector="it_software",
            sectors=["it_software"],
            state_code="IN-MH",
            avg_turnover_3y=75_000_000,
            years_experience=7,
            has_gst=True,
        ),
        ctx_a,
    )
    companies.add_certification(
        comp_a["id"],
        CertificationCreateRequest(cert_type="ISO_9001", expiry_date=date(2028, 6, 1)),
        ctx_a,
    )
    companies.add_experience(
        comp_a["id"],
        ExperienceCreateRequest(
            project_name="Portal A",
            client_name="Dept A",
            is_government=True,
            sector="it_software",
            contract_value=15_000_000,
        ),
        ctx_a,
    )

    # Cyber tender requires ₹15 Cr turnover → hard-gate FAIL even with strong sector/ISO/geo
    cyber_match = intelligence.run_company_match(
        comp_a["id"], MatchRunRequest(tender_id=DEMO_TENDER_CYBER_ID), ctx_a
    )["items"][0]
    assert cyber_match["decision"] == AssessmentDecision.NOT_ELIGIBLE_ON_KNOWN_CRITERIA
    assert cyber_match["mandatory_failures_count"] == 1

    # IT tender match + human override (must preserve engine output & write audit log)
    it_match = intelligence.run_company_match(
        comp_a["id"], MatchRunRequest(tender_id=DEMO_TENDER_IT_ID), ctx_a
    )["items"][0]
    override_res = intelligence.override_assessment_evidence(
        it_match["id"],
        "req-it-projects",
        EvidenceOverrideRequest(
            override_status=RequirementStatus.PASS,
            note="Verified 3 qualifying work orders offline.",
        ),
        ctx_a,
    )
    assert override_res["override"]["override_status"] == "PASS"
    assert any(log["action"] == "eligibility.evidence_overridden" for log in store.audit_logs)

    # Save tender auto-generates checklist items and populates calendar
    saved = intelligence.save_tender(
        DEMO_TENDER_IT_ID, SaveTenderRequest(company_id=comp_a["id"]), ctx_a
    )
    checklist = intelligence.get_saved_checklist(saved["id"], ctx_a)
    assert checklist["total"] == 5

    cal = intelligence.get_calendar_events(ctx_a)
    event_types = {e["type"] for e in cal["items"]}
    assert "pre_bid" in event_types
    assert "submission_deadline" in event_types
    assert "certification_expiry" in event_types
