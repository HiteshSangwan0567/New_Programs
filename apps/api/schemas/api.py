"""Typed request/response models for Milestone 2 FastAPI routes."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from apps.api.schemas.common import MemberRole, ProcurementType, RequirementStatus


class UserProfileCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=1, max_length=120)
    organisation_name: str | None = Field(default=None, min_length=2, max_length=160)
    state_code: str | None = Field(default=None, max_length=16)


class OrganisationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=160)
    gstin: str | None = Field(default=None, max_length=20)
    pan: str | None = Field(default=None, max_length=15)
    country_code: str = Field(default="IN", min_length=2, max_length=2)
    state_code: str | None = Field(default=None, max_length=16)
    billing_email: str | None = Field(default=None, max_length=200)


class MemberAddRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=200)
    role: MemberRole = MemberRole.MEMBER


class CompanyCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    legal_name: str = Field(min_length=2, max_length=200)
    primary_sector: str = Field(min_length=2, max_length=64)
    sectors: list[str] = Field(default_factory=list)
    country_code: str = Field(default="IN", min_length=2, max_length=2)
    state_code: str | None = Field(default=None, max_length=16)
    registered_city: str | None = Field(default=None, max_length=100)
    currency_code: str = Field(default="INR", min_length=3, max_length=3)
    annual_turnover: float | None = Field(default=None, ge=0)
    avg_turnover_3y: float | None = Field(default=None, ge=0)
    consultancy_turnover: float | None = Field(default=None, ge=0)
    net_worth: float | None = None
    years_experience: float | None = Field(default=None, ge=0, le=200)
    employee_count: int | None = Field(default=None, ge=0)
    govt_project_count: int = Field(default=0, ge=0)
    has_gst: bool | None = None
    has_pan: bool | None = None
    is_incorporation_on_file: bool | None = None
    is_blacklisted: bool | None = False
    is_msme: bool | None = None
    is_dpiit_startup: bool | None = None
    branch_states: list[str] = Field(default_factory=list)
    capability_summary: str | None = Field(default=None, max_length=2000)


class CompanyUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    legal_name: str | None = Field(default=None, min_length=2, max_length=200)
    primary_sector: str | None = Field(default=None, min_length=2, max_length=64)
    sectors: list[str] | None = None
    state_code: str | None = Field(default=None, max_length=16)
    registered_city: str | None = Field(default=None, max_length=100)
    annual_turnover: float | None = Field(default=None, ge=0)
    avg_turnover_3y: float | None = Field(default=None, ge=0)
    consultancy_turnover: float | None = Field(default=None, ge=0)
    net_worth: float | None = None
    years_experience: float | None = Field(default=None, ge=0, le=200)
    employee_count: int | None = Field(default=None, ge=0)
    govt_project_count: int | None = Field(default=None, ge=0)
    has_gst: bool | None = None
    has_pan: bool | None = None
    is_incorporation_on_file: bool | None = None
    is_blacklisted: bool | None = None
    is_msme: bool | None = None
    is_dpiit_startup: bool | None = None
    branch_states: list[str] | None = None
    capability_summary: str | None = Field(default=None, max_length=2000)


class ExperienceCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_name: str = Field(min_length=2, max_length=240)
    client_name: str = Field(min_length=2, max_length=200)
    is_government: bool = False
    sector: str = Field(min_length=2, max_length=64)
    currency_code: str = Field(default="INR", min_length=3, max_length=3)
    contract_value: float | None = Field(default=None, ge=0)
    completion_date: date | None = None
    status: Literal["ongoing", "completed", "terminated"] = "completed"
    description: str | None = Field(default=None, max_length=1000)


class CertificationCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cert_type: str = Field(min_length=2, max_length=64)
    cert_number: str | None = Field(default=None, max_length=100)
    issuer: str | None = Field(default=None, max_length=160)
    issued_date: date | None = None
    expiry_date: date | None = None


class DocumentUploadUrlRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    file_name: str = Field(min_length=1, max_length=200)
    mime_type: Literal[
        "application/pdf",
        "image/png",
        "image/jpeg",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ]
    size_bytes: int = Field(gt=0, le=52_428_800)


class DocumentMetadataCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    doc_category: Literal[
        "incorporation",
        "gst",
        "pan",
        "financial_statement",
        "work_order",
        "completion_certificate",
        "certification",
        "epf_esic",
        "msme_udyam",
        "startup_dpiit",
        "statutory_declaration",
        "other",
    ]
    title: str = Field(min_length=1, max_length=200)
    storage_path: str = Field(min_length=5, max_length=400)
    mime_type: str = Field(min_length=3, max_length=120)
    size_bytes: int = Field(gt=0, le=52_428_800)
    sha256_hash: str | None = Field(default=None, max_length=128)
    valid_from: date | None = None
    valid_until: date | None = None


class SavedSearchCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=120)
    filters: dict[str, Any] = Field(default_factory=dict)
    alert_enabled: bool = True
    frequency: Literal["daily", "weekly", "off"] = "daily"


class MatchRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tender_id: str | None = None


class EvidenceOverrideRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    override_status: RequirementStatus
    note: str = Field(min_length=3, max_length=1000)


class SaveTenderRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    company_id: str | None = None
    notes: str | None = Field(default=None, max_length=2000)


class SavedTenderUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    stage: Literal["evaluating", "go", "preparing", "submitted", "no_go"] | None = None
    assigned_to: str | None = None
    notes: str | None = Field(default=None, max_length=2000)


class ChecklistItemUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["pending", "in_progress", "ready", "missing", "expired", "waived"] | None = None
    linked_document_id: str | None = None
    assigned_to: str | None = None
    due_at: datetime | None = None


class TenderSummary(BaseModel):
    id: str
    title: str
    reference_no: str | None
    buyer_name: str
    source_code: str
    official_url: str
    sector: str
    procurement_type: ProcurementType
    country_code: str
    region_code: str
    currency_code: str
    estimated_value: float | None
    emd_amount: float | None
    tender_fee: float | None
    published_at: str | None
    pre_bid_at: str | None = None
    submission_deadline_at: str | None
    status: str
    quality_score: int
    verification_status: str
    last_verified_at: str | None
    is_demo: bool
    amendment_count: int = 0
