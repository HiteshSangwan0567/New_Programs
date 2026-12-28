"""Deterministic BidSutra eligibility rules and weighted scoring engine (v1.0.0).

Design invariants (docs/06_ELIGIBILITY_ENGINE.md):
- Hard mandatory FAIL gates ALWAYS override the weighted score.
- Missing evidence yields UNKNOWN (never PASS).
- Ambiguous/qualitative/expiring items yield REVIEW.
- Never compares values across mismatched currencies.
- Never claims legal eligibility.
"""

from __future__ import annotations

from datetime import date

from apps.api.schemas.common import AssessmentDecision, RequirementStatus
from apps.api.schemas.eligibility import (
    CompanySnapshot,
    EligibilityAssessmentResult,
    RequirementAssessment,
    TenderRequirementInput,
    TenderSnapshot,
)

ENGINE_VERSION = "1.0.0"

DIMENSION_WEIGHTS: dict[str, int] = {
    "financial": 25,
    "technical_experience": 25,
    "sector_alignment": 15,
    "geographical": 10,
    "certifications": 10,
    "human_resources": 10,
    "other": 5,
}


def _dimension_for_code(taxonomy_code: str) -> str:
    prefix = taxonomy_code.split(".", 1)[0]
    mapping = {
        "fin": "financial",
        "exp": "technical_experience",
        "tech": "certifications",
        "hr": "human_resources",
        "geo": "geographical",
        "leg": "other",
        "ops": "other",
        "com": "other",
        "cmp": "other",
    }
    return mapping.get(prefix, "other")


def _evaluate_turnover(
    req: TenderRequirementInput,
    company: CompanySnapshot,
    tender_currency: str,
) -> tuple[RequirementStatus, float, str | None, str]:
    if req.expected_numeric is None:
        return (
            RequirementStatus.UNKNOWN,
            0.0,
            None,
            "Tender turnover threshold is missing or unverified.",
        )
    if company.currency_code != tender_currency:
        return (
            RequirementStatus.REVIEW,
            0.0,
            f"Company currency {company.currency_code} vs tender {tender_currency}",
            "Currency mismatch requires manual FX verification.",
        )

    if req.taxonomy_code == "fin.consultancy_turnover":
        actual = company.consultancy_turnover
        if actual is None:
            if company.annual_turnover is not None:
                return (
                    RequirementStatus.REVIEW,
                    0.0,
                    f"Total annual turnover {company.annual_turnover:,.0f} {company.currency_code}",
                    "Consultancy-specific turnover is missing; total turnover alone cannot pass.",
                )
            return (
                RequirementStatus.UNKNOWN,
                0.0,
                None,
                "Consultancy-specific turnover is not recorded in company profile.",
            )
    elif req.metric_type == "average_annual" or req.taxonomy_code == "fin.avg_annual_turnover":
        actual = company.avg_turnover_3y
        if actual is None:
            return (
                RequirementStatus.UNKNOWN,
                0.0,
                None,
                "3-year average annual turnover is not recorded in company profile.",
            )
    else:
        actual = company.annual_turnover
        if actual is None:
            return (
                RequirementStatus.UNKNOWN,
                0.0,
                None,
                "Annual turnover is not recorded in company profile.",
            )

    summary = f"{actual:,.0f} {company.currency_code} vs required {req.expected_numeric:,.0f}"
    if actual >= req.expected_numeric:
        return (RequirementStatus.PASS, 1.0, summary, "Recorded turnover meets threshold.")
    return (RequirementStatus.FAIL, 0.0, summary, "Recorded turnover is below required threshold.")


def _evaluate_requirement(
    req: TenderRequirementInput,
    company: CompanySnapshot,
    tender: TenderSnapshot,
    reference_date: date,
) -> RequirementAssessment:
    dimension = _dimension_for_code(req.taxonomy_code)
    code = req.taxonomy_code
    status = RequirementStatus.REVIEW
    credit = 0.0
    evidence: str | None = None
    rationale = "Requires manual review against official RFP clause."

    if code in {"fin.avg_annual_turnover", "fin.annual_turnover", "fin.consultancy_turnover"}:
        status, credit, evidence, rationale = _evaluate_turnover(req, company, tender.currency_code)

    elif code == "fin.net_worth":
        if req.expected_numeric is None or company.net_worth is None:
            status = RequirementStatus.UNKNOWN
            rationale = "Net worth evidence or tender threshold is missing."
        elif company.currency_code != tender.currency_code:
            status = RequirementStatus.REVIEW
            rationale = "Currency mismatch requires manual FX verification."
        elif company.net_worth >= req.expected_numeric:
            status, credit = RequirementStatus.PASS, 1.0
            evidence = f"Net worth {company.net_worth:,.0f} {company.currency_code}"
            rationale = "Recorded net worth meets threshold."
        else:
            status = RequirementStatus.FAIL
            evidence = f"Net worth {company.net_worth:,.0f} {company.currency_code}"
            rationale = "Recorded net worth is below required threshold."

    elif code == "exp.years_operation":
        if req.expected_numeric is None or company.years_experience is None:
            status = RequirementStatus.UNKNOWN
            rationale = "Years in operation missing on profile or tender."
        elif company.years_experience >= req.expected_numeric:
            status, credit = RequirementStatus.PASS, 1.0
            evidence = f"{company.years_experience} years experience"
            rationale = "Years in operation meet requirement."
        else:
            status = RequirementStatus.FAIL
            evidence = f"{company.years_experience} years experience"
            rationale = "Years in operation are below requirement."

    elif code == "exp.similar_projects_count":
        completed = [p for p in company.projects if p.status == "completed"]
        matching = [
            p
            for p in completed
            if tender.sector is None or p.sector.lower() == tender.sector.lower()
        ]
        if req.expected_numeric is None:
            status = RequirementStatus.UNKNOWN
            rationale = "Required similar project count is missing."
        elif not matching:
            status = RequirementStatus.UNKNOWN
            rationale = "No matching completed sector projects recorded in profile."
        elif len(matching) >= req.expected_numeric:
            if req.needs_review:
                status, credit = RequirementStatus.REVIEW, 0.5
                rationale = (
                    f"{len(matching)} sector-matched projects found; confirm scope similarity."
                )
            else:
                status, credit = RequirementStatus.PASS, 1.0
                rationale = "Completed matching project count meets threshold."
            evidence = f"{len(matching)} completed projects in {tender.sector or 'sector'}"
        else:
            status, credit = RequirementStatus.REVIEW, 0.25
            evidence = f"{len(matching)} vs {int(req.expected_numeric)} required"
            rationale = "Fewer sector-matched projects found; verify if other work qualifies."

    elif code == "exp.govt_experience":
        min_count = req.expected_numeric or 1
        if company.govt_project_count >= min_count:
            status, credit = RequirementStatus.PASS, 1.0
            evidence = f"{company.govt_project_count} government projects"
            rationale = "Government project count meets requirement."
        elif company.govt_project_count == 0:
            status = RequirementStatus.UNKNOWN
            rationale = "No government projects recorded in profile."
        else:
            status = RequirementStatus.FAIL
            evidence = f"{company.govt_project_count} vs {int(min_count)} required"
            rationale = "Government project count below requirement."

    elif code in {"tech.iso_9001", "tech.iso_27001", "tech.cmmi"}:
        target = (req.expected_text or code.split(".", 1)[1]).upper().replace("-", "_")
        matches = [c for c in company.certifications if target in c.cert_type.upper()]
        if not matches:
            status = RequirementStatus.UNKNOWN
            rationale = f"No {target} certificate found on file."
        else:
            cert = matches[0]
            evidence = f"{cert.cert_type} (expiry: {cert.expiry_date or 'unspecified'})"
            if cert.expiry_date is None:
                status, credit = RequirementStatus.REVIEW, 0.5
                rationale = "Certificate recorded without expiry date; verify validity."
            elif cert.expiry_date < reference_date:
                status = RequirementStatus.FAIL
                rationale = "Certificate expired before bid reference date."
            elif (cert.expiry_date - reference_date).days <= 30:
                status, credit = RequirementStatus.REVIEW, 0.6
                rationale = "Certificate expires within 30 days; verify renewal timeline."
            else:
                status, credit = RequirementStatus.PASS, 1.0
                rationale = "Active unexpired certificate found on file."

    elif code == "hr.min_headcount":
        if req.expected_numeric is None or company.employee_count is None:
            status = RequirementStatus.UNKNOWN
            rationale = "Headcount missing on profile or tender."
        elif company.employee_count >= req.expected_numeric:
            status, credit = RequirementStatus.PASS, 1.0
            evidence = f"{company.employee_count} employees"
            rationale = "Headcount meets requirement."
        else:
            status = RequirementStatus.FAIL
            evidence = f"{company.employee_count} vs {int(req.expected_numeric)} required"
            rationale = "Headcount below requirement."

    elif code == "geo.state_office":
        target_state = req.expected_text or tender.region_code
        known_states = {s.upper() for s in ([company.state_code] if company.state_code else []) + company.branch_states}
        if not target_state or not known_states:
            status = RequirementStatus.UNKNOWN
            rationale = "Required state or company state presence is unspecified."
        elif target_state.upper() in known_states or target_state.upper() == "IN-CENTRAL":
            status, credit = RequirementStatus.PASS, 1.0
            evidence = f"Presence in {target_state}"
            rationale = "Company location matches required geography."
        else:
            status = RequirementStatus.REVIEW
            evidence = f"Profile states: {', '.join(sorted(known_states))}"
            rationale = f"No office recorded in {target_state}; confirm if post-award office allowed."

    elif code == "leg.gst":
        if company.has_gst is True:
            status, credit, evidence, rationale = RequirementStatus.PASS, 1.0, "GST on file", "GST registration recorded."
        elif company.has_gst is False:
            status, evidence, rationale = RequirementStatus.FAIL, "No GST", "GST registration marked absent."
        else:
            status, rationale = RequirementStatus.UNKNOWN, "GST status not recorded."

    elif code == "leg.pan":
        if company.has_pan is True:
            status, credit, evidence, rationale = RequirementStatus.PASS, 1.0, "PAN on file", "PAN recorded."
        elif company.has_pan is False:
            status, evidence, rationale = RequirementStatus.FAIL, "No PAN", "PAN marked absent."
        else:
            status, rationale = RequirementStatus.UNKNOWN, "PAN status not recorded."

    elif code == "leg.incorporation":
        if company.is_incorporation_on_file is True:
            status, credit, evidence, rationale = RequirementStatus.PASS, 1.0, "Incorporation doc on file", "Incorporation certificate recorded."
        elif company.is_incorporation_on_file is False:
            status, evidence, rationale = RequirementStatus.FAIL, "Missing incorporation", "Incorporation marked absent."
        else:
            status, rationale = RequirementStatus.UNKNOWN, "Incorporation status not recorded."

    elif code == "cmp.non_blacklisting":
        if company.is_blacklisted is True:
            status, evidence, rationale = RequirementStatus.FAIL, "Flagged blacklisted", "Company profile indicates active debarment/blacklisting."
        elif company.is_blacklisted is False:
            status, credit, evidence, rationale = RequirementStatus.REVIEW, 0.5, "Self-declared non-blacklisted", "Signed tender-specific affidavit still required."
        else:
            status, rationale = RequirementStatus.UNKNOWN, "Blacklisting declaration status unspecified."

    else:
        status, credit = RequirementStatus.REVIEW, 0.0
        rationale = "Clause requires manual verification against official RFP."

    if req.needs_review and status == RequirementStatus.PASS:
        status = RequirementStatus.REVIEW
        credit = min(credit, 0.7)
        rationale = f"{rationale} Flagged for human confirmation."

    return RequirementAssessment(
        requirement_id=req.requirement_id,
        taxonomy_code=req.taxonomy_code,
        title=req.title,
        dimension=dimension,
        is_mandatory=req.is_mandatory,
        status=status,
        score_credit=credit,
        evidence_summary=evidence,
        rationale=rationale,
        source_page=req.evidence_page,
        clause_ref=req.clause_ref,
    )


def assess_tender(
    company: CompanySnapshot,
    tender: TenderSnapshot,
    *,
    as_of_date: date | None = None,
) -> EligibilityAssessmentResult:
    """Evaluate a company profile against a tender deterministically."""
    reference_date = tender.submission_deadline_date or as_of_date or date.today()
    results = [_evaluate_requirement(req, company, tender, reference_date) for req in tender.requirements]

    # Group earned credits per scoring dimension.
    dim_buckets: dict[str, list[float]] = {k: [] for k in DIMENSION_WEIGHTS}
    for r in results:
        if r.status != RequirementStatus.NOT_APPLICABLE:
            dim_buckets[r.dimension].append(r.score_credit)

    # Sector alignment derived from profile sector overlap.
    company_sectors = {s.lower() for s in [company.primary_sector, *company.sectors]}
    if tender.sector and tender.sector.lower() in company_sectors:
        dim_buckets["sector_alignment"].append(1.0)
    elif tender.sector:
        dim_buckets["sector_alignment"].append(0.0)

    # Geography baseline bonus when no explicit geo requirement exists.
    if not dim_buckets["geographical"] and tender.region_code:
        states = {s.upper() for s in ([company.state_code] if company.state_code else []) + company.branch_states}
        if tender.region_code.upper() == "IN-CENTRAL" or tender.region_code.upper() in states:
            dim_buckets["geographical"].append(1.0)
        elif states:
            dim_buckets["geographical"].append(0.5)

    dimension_scores: dict[str, float] = {}
    weighted_total = 0.0
    for dim, weight in DIMENSION_WEIGHTS.items():
        vals = dim_buckets[dim]
        ratio = (sum(vals) / len(vals)) if vals else 0.0
        pts = round(ratio * weight, 2)
        dimension_scores[dim] = pts
        weighted_total += pts

    mandatory_failures = [r for r in results if r.is_mandatory and r.status == RequirementStatus.FAIL]
    unknowns = [r for r in results if r.status == RequirementStatus.UNKNOWN]
    reviews = [r for r in results if r.status == RequirementStatus.REVIEW]
    mandatory_open = [
        r for r in results if r.is_mandatory and r.status in {RequirementStatus.UNKNOWN, RequirementStatus.REVIEW}
    ]

    if mandatory_failures:
        decision = AssessmentDecision.NOT_ELIGIBLE_ON_KNOWN_CRITERIA
        recommendation = (
            f"{len(mandatory_failures)} mandatory criteria failed on recorded profile data. "
            "Verify against the official tender document before investing bid effort."
        )
    elif not results:
        decision = AssessmentDecision.INSUFFICIENT_DATA
        recommendation = "No structured tender requirements are available yet; inspect official RFP."
    elif mandatory_open:
        decision = AssessmentDecision.HUMAN_REVIEW_REQUIRED
        recommendation = (
            f"Review {len(mandatory_open)} mandatory unverified/ambiguous requirement(s) "
            "before proceeding. No eligibility confirmation yet."
        )
    else:
        decision = AssessmentDecision.POTENTIAL_MATCH
        recommendation = (
            "All parsed mandatory criteria matched recorded profile data. "
            "Independently confirm full RFP compliance before bidding."
        )

    evaluated_decisive = sum(
        1 for r in results if r.status in {RequirementStatus.PASS, RequirementStatus.FAIL}
    )
    coverage = round((evaluated_decisive / len(results)) * 100.0, 2) if results else 0.0

    return EligibilityAssessmentResult(
        engine_version=ENGINE_VERSION,
        tender_id=tender.tender_id,
        company_id=company.company_id,
        decision=decision,
        weighted_score=round(min(100.0, max(0.0, weighted_total)), 2),
        coverage_percent=coverage,
        dimension_scores=dimension_scores,
        mandatory_failures_count=len(mandatory_failures),
        unknown_count=len(unknowns),
        review_count=len(reviews),
        recommendation_text=recommendation,
        results=results,
    )
