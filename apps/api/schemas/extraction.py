"""Pydantic v2 mirror of ai/extraction/schema.json with strict non-inference checks."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class MonetaryField(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: float | None = Field(default=None, ge=0)
    raw_text: str | None = None
    evidence_page: int | None = Field(default=None, ge=1)
    clause_ref: str | None = None
    confidence: float | None = Field(default=None, ge=0, le=1)


class DateField(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: str | None = None
    raw_text: str | None = None
    evidence_page: int | None = Field(default=None, ge=1)
    clause_ref: str | None = None
    has_explicit_time: bool = False
    confidence: float | None = Field(default=None, ge=0, le=1)


class IdentificationBlock(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = None
    title_evidence_page: int | None = Field(default=None, ge=1)
    reference_no: str | None = None
    buyer: str | None = None
    department: str | None = None
    sector: str | None = None
    procurement_type: Literal["goods", "works", "services", "consultancy"] | None = None
    country_code: str = Field(min_length=2, max_length=2)
    region_code: str | None = None


class FinancialBlock(BaseModel):
    model_config = ConfigDict(extra="forbid")

    currency: str = Field(default="INR", min_length=3, max_length=3)
    estimated_value: MonetaryField
    emd: MonetaryField
    tender_fee: MonetaryField
    pbg_percent: MonetaryField


class DatesBlock(BaseModel):
    model_config = ConfigDict(extra="forbid")

    timezone: str = "Asia/Kolkata"
    publication_date: DateField
    pre_bid_date: DateField
    query_deadline: DateField
    submission_deadline: DateField
    opening_date: DateField


class ContractBlock(BaseModel):
    model_config = ConfigDict(extra="forbid")

    duration_months: float | None = Field(default=None, ge=0)
    deliverables: list[str] = Field(default_factory=list)
    payment_terms: str | None = None


class TurnoverEligibility(BaseModel):
    value: float | None = Field(default=None, ge=0)
    currency: str = "INR"
    metric_type: Literal["annual_each_year", "average_annual", "cumulative"] | None = None
    period_years: int | None = Field(default=None, ge=1)
    financial_years: list[str] = Field(default_factory=list)
    scope: str | None = None
    evidence_page: int | None = Field(default=None, ge=1)
    clause_ref: str | None = None
    raw_text: str | None = None


class SimilarProjectsEligibility(BaseModel):
    count: int | None = Field(default=None, ge=1)
    min_project_value: float | None = Field(default=None, ge=0)
    similarity_scope: str | None = None
    period_years: int | None = Field(default=None, ge=1)
    govt_only: bool | None = None
    evidence_page: int | None = Field(default=None, ge=1)
    clause_ref: str | None = None
    raw_text: str | None = None


class CertEligibility(BaseModel):
    cert_type: str
    is_mandatory: bool
    evidence_page: int | None = Field(default=None, ge=1)
    clause_ref: str | None = None


class EligibilityBlock(BaseModel):
    model_config = ConfigDict(extra="forbid")

    minimum_turnover: TurnoverEligibility | None = None
    similar_projects: SimilarProjectsEligibility | None = None
    certifications: list[CertEligibility] = Field(default_factory=list)


class ExtractedRequirement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    taxonomy_code: str = Field(min_length=3)
    title: str = Field(min_length=3)
    is_mandatory: bool
    operator: (
        Literal["gte", "lte", "eq", "in", "exists", "bool_true", "bool_false", "review"] | None
    ) = None
    expected_numeric: float | None = None
    expected_unit: str | None = None
    expected_text: str | None = None
    period_years: int | None = Field(default=None, ge=1, le=30)
    metric_type: (
        Literal[
            "annual_each_year",
            "average_annual",
            "cumulative",
            "single_project",
            "similar_sector",
            "any_project",
        ]
        | None
    ) = None
    financial_years: list[str] = Field(default_factory=list)
    clause_ref: str | None = None
    evidence_page: int | None = Field(default=None, ge=1)
    verbatim_text: str = Field(min_length=1)
    needs_review: bool = False
    confidence: float = Field(ge=0, le=1)


class SubmissionDocument(BaseModel):
    name: str
    form_code: str | None = None
    is_mandatory: bool
    evidence_page: int | None = Field(default=None, ge=1)


class EvaluationCriteria(BaseModel):
    method: str | None = None
    technical_weight: float | None = Field(default=None, ge=0, le=100)
    financial_weight: float | None = Field(default=None, ge=0, le=100)
    min_technical_score: float | None = Field(default=None, ge=0, le=100)
    evidence_page: int | None = Field(default=None, ge=1)


class BoqItem(BaseModel):
    item_no: str | None = None
    description: str
    unit: str | None = None
    quantity: float | None = Field(default=None, ge=0)
    estimated_rate: float | None = Field(default=None, ge=0)
    evidence_page: int | None = Field(default=None, ge=1)


class ConflictValue(BaseModel):
    value: str | float | None = None
    source_label: str
    evidence_page: int | None = Field(default=None, ge=1)


class ConflictItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    field_path: str
    description: str
    values_seen: list[ConflictValue] = Field(min_length=2)
    severity: Literal["critical", "high", "medium", "low"]


class TenderExtraction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1.0.0"]
    tender_id: str = Field(min_length=1)
    source_document_hash: str | None = None
    is_demo: bool = False
    identification: IdentificationBlock
    financial: FinancialBlock
    dates: DatesBlock
    contract: ContractBlock | None = None
    eligibility: EligibilityBlock
    requirements: list[ExtractedRequirement] = Field(default_factory=list)
    submission_documents: list[SubmissionDocument] = Field(default_factory=list)
    evaluation_criteria: EvaluationCriteria | None = None
    boq_items: list[BoqItem] = Field(default_factory=list)
    missing_fields: list[str] = Field(default_factory=list)
    conflicts: list[ConflictItem] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1)
    warnings: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_critical_evidence_and_dates(self) -> TenderExtraction:
        """Enforce non-inference checks as warnings/errors per 05_AI_EXTRACTION_SPEC."""
        # Non-null financial values must carry source-page attribution.
        for name in ("estimated_value", "emd", "tender_fee", "pbg_percent"):
            mf: MonetaryField = getattr(self.financial, name)
            if mf.value is not None and mf.evidence_page is None:
                raise ValueError(f"financial.{name} has a value without evidence_page attribution")

        # Non-null critical date values must carry source-page attribution.
        for name in (
            "publication_date",
            "pre_bid_date",
            "query_deadline",
            "submission_deadline",
            "opening_date",
        ):
            df: DateField = getattr(self.dates, name)
            if df.value is not None and df.evidence_page is None:
                raise ValueError(f"dates.{name} has a value without evidence_page attribution")

        # Mandatory requirements must carry source-page attribution.
        for idx, req in enumerate(self.requirements):
            if req.is_mandatory and req.evidence_page is None:
                raise ValueError(f"requirements[{idx}] is mandatory without evidence_page")

        # Check obvious date inversion when full ISO timestamps are present.
        pub = self.dates.publication_date.value
        sub = self.dates.submission_deadline.value
        if pub and sub:
            try:
                pub_dt = datetime.fromisoformat(pub)
                sub_dt = datetime.fromisoformat(sub)
                if sub_dt < pub_dt:
                    self.warnings.append(
                        "Date inversion detected: submission_deadline precedes publication_date."
                    )
            except ValueError:
                self.warnings.append("Unable to compare publication_date and submission_deadline.")

        # Track missing critical fields explicitly.
        expected_missing = {
            "financial.emd": self.financial.emd.value,
            "financial.tender_fee": self.financial.tender_fee.value,
            "dates.submission_deadline": self.dates.submission_deadline.value,
        }
        for path, val in expected_missing.items():
            if val is None and path not in self.missing_fields:
                self.missing_fields.append(path)

        return self
