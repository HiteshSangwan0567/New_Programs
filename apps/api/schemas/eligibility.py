"""Typed input/output schemas for BidSutra's deterministic eligibility engine."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field

from apps.api.schemas.common import AssessmentDecision, RequirementStatus


class CompanyProject(BaseModel):
    project_name: str
    sector: str
    is_government: bool = False
    contract_value: float | None = Field(default=None, ge=0)
    completion_date: date | None = None
    status: str = "completed"


class CompanyCertification(BaseModel):
    cert_type: str
    expiry_date: date | None = None
    verified: bool = False


class CompanySnapshot(BaseModel):
    company_id: str
    legal_name: str
    primary_sector: str
    sectors: list[str] = Field(default_factory=list)
    state_code: str | None = None
    branch_states: list[str] = Field(default_factory=list)
    currency_code: str = "INR"
    annual_turnover: float | None = Field(default=None, ge=0)
    avg_turnover_3y: float | None = Field(default=None, ge=0)
    consultancy_turnover: float | None = Field(default=None, ge=0)
    net_worth: float | None = None
    years_experience: float | None = Field(default=None, ge=0)
    employee_count: int | None = Field(default=None, ge=0)
    govt_project_count: int = Field(default=0, ge=0)
    has_gst: bool | None = None
    has_pan: bool | None = None
    is_incorporation_on_file: bool | None = None
    is_blacklisted: bool | None = None
    certifications: list[CompanyCertification] = Field(default_factory=list)
    projects: list[CompanyProject] = Field(default_factory=list)


class TenderRequirementInput(BaseModel):
    requirement_id: str
    taxonomy_code: str
    title: str
    is_mandatory: bool = True
    operator: str | None = None
    expected_numeric: float | None = None
    expected_unit: str | None = None
    expected_text: str | None = None
    metric_type: str | None = None
    period_years: int | None = None
    evidence_page: int | None = Field(default=None, ge=1)
    clause_ref: str | None = None
    needs_review: bool = False


class TenderSnapshot(BaseModel):
    tender_id: str
    title: str
    sector: str | None = None
    region_code: str | None = None
    currency_code: str = "INR"
    submission_deadline_date: date | None = None
    requirements: list[TenderRequirementInput] = Field(default_factory=list)


class RequirementAssessment(BaseModel):
    requirement_id: str
    taxonomy_code: str
    title: str
    dimension: str
    is_mandatory: bool
    status: RequirementStatus
    score_credit: float = Field(ge=0, le=1)
    evidence_summary: str | None = None
    rationale: str
    source_page: int | None = None
    clause_ref: str | None = None


class EligibilityAssessmentResult(BaseModel):
    engine_version: str = "1.0.0"
    tender_id: str
    company_id: str
    decision: AssessmentDecision
    weighted_score: float = Field(ge=0, le=100)
    coverage_percent: float = Field(ge=0, le=100)
    dimension_scores: dict[str, float]
    mandatory_failures_count: int
    unknown_count: int
    review_count: int
    recommendation_text: str
    disclaimer: str = (
        "Indicative assessment only. Not a legal eligibility confirmation. "
        "Always verify requirements against the official tender document."
    )
    results: list[RequirementAssessment]
