"""Unit tests for deterministic eligibility rules engine."""

from __future__ import annotations

from datetime import date

from apps.api.schemas.common import AssessmentDecision, RequirementStatus
from apps.api.schemas.eligibility import (
    CompanyCertification,
    CompanyProject,
    CompanySnapshot,
    TenderRequirementInput,
    TenderSnapshot,
)
from apps.api.services.eligibility_engine import DIMENSION_WEIGHTS, assess_tender


def _demo_company() -> CompanySnapshot:
    return CompanySnapshot(
        company_id="cmp-1",
        legal_name="ABC Tech Demo",
        primary_sector="it_software",
        sectors=["it_software", "consultancy"],
        state_code="IN-MH",
        branch_states=["IN-MH"],
        annual_turnover=80_000_000,
        avg_turnover_3y=75_000_000,
        net_worth=20_000_000,
        years_experience=7,
        employee_count=65,
        govt_project_count=4,
        has_gst=True,
        has_pan=True,
        is_incorporation_on_file=True,
        is_blacklisted=False,
        certifications=[
            CompanyCertification(cert_type="ISO_9001", expiry_date=date(2028, 1, 1), verified=True),
            CompanyCertification(cert_type="ISO_27001", expiry_date=date(2026, 7, 15), verified=True),
        ],
        projects=[
            CompanyProject(project_name="P1", sector="it_software", is_government=True, contract_value=10_000_000),
            CompanyProject(project_name="P2", sector="it_software", is_government=True, contract_value=12_000_000),
            CompanyProject(project_name="P3", sector="it_software", is_government=True, contract_value=15_000_000),
        ],
    )


def test_dimension_weights_sum_to_100() -> None:
    assert sum(DIMENSION_WEIGHTS.values()) == 100


def test_mandatory_fail_overrides_high_score() -> None:
    company = _demo_company()
    tender = TenderSnapshot(
        tender_id="t-1",
        title="Large IT Portal",
        sector="it_software",
        region_code="IN-MH",
        submission_deadline_date=date(2026, 6, 1),
        requirements=[
            TenderRequirementInput(
                requirement_id="r1",
                taxonomy_code="fin.avg_annual_turnover",
                title="Turnover >= 15 Cr",
                is_mandatory=True,
                expected_numeric=150_000_000,
                evidence_page=10,
            ),
            TenderRequirementInput(
                requirement_id="r2",
                taxonomy_code="exp.years_operation",
                title=">= 5 years",
                is_mandatory=True,
                expected_numeric=5,
                evidence_page=11,
            ),
            TenderRequirementInput(
                requirement_id="r3",
                taxonomy_code="tech.iso_9001",
                title="ISO 9001",
                is_mandatory=True,
                expected_text="ISO_9001",
                evidence_page=12,
            ),
            TenderRequirementInput(
                requirement_id="r4",
                taxonomy_code="hr.min_headcount",
                title=">= 30 staff",
                is_mandatory=False,
                expected_numeric=30,
                evidence_page=13,
            ),
            TenderRequirementInput(
                requirement_id="r5",
                taxonomy_code="geo.state_office",
                title="Maharashtra office",
                is_mandatory=True,
                expected_text="IN-MH",
                evidence_page=14,
            ),
        ],
    )
    res = assess_tender(company, tender)
    assert res.decision == AssessmentDecision.NOT_ELIGIBLE_ON_KNOWN_CRITERIA
    assert res.mandatory_failures_count == 1
    assert res.weighted_score >= 70.0


def test_consultancy_turnover_never_passes_from_total_turnover() -> None:
    company = _demo_company()
    company.consultancy_turnover = None
    tender = TenderSnapshot(
        tender_id="t-2",
        title="PMU Consultancy",
        sector="consultancy",
        requirements=[
            TenderRequirementInput(
                requirement_id="r1",
                taxonomy_code="fin.consultancy_turnover",
                title="Consultancy turnover >= 3 Cr",
                is_mandatory=True,
                expected_numeric=30_000_000,
                evidence_page=9,
            )
        ],
    )
    res = assess_tender(company, tender)
    assert res.results[0].status == RequirementStatus.REVIEW
    assert res.decision == AssessmentDecision.HUMAN_REVIEW_REQUIRED


def test_expiring_and_expired_certificates() -> None:
    company = _demo_company()
    tender_expiring = TenderSnapshot(
        tender_id="t-3",
        title="Cybersecurity Audit",
        sector="it_software",
        submission_deadline_date=date(2026, 7, 1),  # 14 days before ISO_27001 expiry
        requirements=[
            TenderRequirementInput(
                requirement_id="r1",
                taxonomy_code="tech.iso_27001",
                title="ISO 27001",
                is_mandatory=True,
                expected_text="ISO_27001",
                evidence_page=5,
            )
        ],
    )
    res_expiring = assess_tender(company, tender_expiring)
    assert res_expiring.results[0].status == RequirementStatus.REVIEW

    tender_expired = tender_expiring.model_copy(
        update={"submission_deadline_date": date(2026, 8, 1)}
    )
    res_expired = assess_tender(company, tender_expired)
    assert res_expired.results[0].status == RequirementStatus.FAIL
    assert res_expired.decision == AssessmentDecision.NOT_ELIGIBLE_ON_KNOWN_CRITERIA


def test_currency_mismatch_returns_review() -> None:
    company = _demo_company()
    tender = TenderSnapshot(
        tender_id="t-4",
        title="World Bank IT Advisory",
        sector="it_software",
        currency_code="USD",
        requirements=[
            TenderRequirementInput(
                requirement_id="r1",
                taxonomy_code="fin.avg_annual_turnover",
                title="Turnover >= 1M USD",
                is_mandatory=True,
                expected_numeric=1_000_000,
                evidence_page=4,
            )
        ],
    )
    res = assess_tender(company, tender)
    assert res.results[0].status == RequirementStatus.REVIEW


def test_empty_requirements_and_potential_match() -> None:
    company = _demo_company()
    empty = assess_tender(company, TenderSnapshot(tender_id="t-5", title="Sparse Tender"))
    assert empty.decision == AssessmentDecision.INSUFFICIENT_DATA
    assert empty.coverage_percent == 0.0

    matched = assess_tender(
        company,
        TenderSnapshot(
            tender_id="t-6",
            title="Matched IT Tender",
            sector="it_software",
            region_code="IN-MH",
            submission_deadline_date=date(2026, 5, 1),
            requirements=[
                TenderRequirementInput(
                    requirement_id="r1",
                    taxonomy_code="fin.avg_annual_turnover",
                    title="Turnover >= 5 Cr",
                    expected_numeric=50_000_000,
                ),
                TenderRequirementInput(
                    requirement_id="r2",
                    taxonomy_code="leg.gst",
                    title="Valid GST",
                ),
                TenderRequirementInput(
                    requirement_id="r3",
                    taxonomy_code="tech.iso_9001",
                    title="ISO 9001",
                    expected_text="ISO_9001",
                ),
            ],
        ),
    )
    assert matched.decision == AssessmentDecision.POTENTIAL_MATCH
    assert matched.coverage_percent == 100.0
    assert "Not a legal eligibility confirmation" in matched.disclaimer
