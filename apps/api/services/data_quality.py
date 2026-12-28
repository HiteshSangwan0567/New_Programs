"""Deterministic tender data quality scoring (0-100) per docs/04_DATA_SOURCE_REGISTER.md."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime


@dataclass(frozen=True)
class QualityInput:
    source_authenticity: str  # "official" | "authorised_provider" | "manual_upload" | "demo"
    has_title: bool
    has_buyer: bool
    has_ref_no: bool
    has_sector: bool
    has_procurement_type: bool
    has_region_code: bool
    has_estimated_value: bool
    doc_availability: str  # "stored_hashed" | "link_only" | "none"
    submission_deadline_at: datetime | None
    last_verified_at: datetime | None
    duplicate_state: str  # "unique_or_high_conf" | "needs_review" | "unknown"
    is_demo: bool = False


@dataclass(frozen=True)
class QualityScoreResult:
    score: int
    verification_status: str  # "verified" | "partial" | "unverified" | "demo"
    breakdown: dict[str, int]
    reasons: list[str]


def compute_quality_score(data: QualityInput, *, now: datetime | None = None) -> QualityScoreResult:
    """Compute deterministic 0-100 quality score and enforce missing-deadline cap."""
    current = now or datetime.now(UTC)
    reasons: list[str] = []

    if data.is_demo or data.source_authenticity == "demo":
        return QualityScoreResult(
            score=0,
            verification_status="demo",
            breakdown={
                "source_authenticity": 0,
                "field_completeness": 0,
                "document_availability": 0,
                "deadline_verification": 0,
                "duplicate_confidence": 0,
                "freshness": 0,
            },
            reasons=["Demo record excluded from verified quality scoring."],
        )

    auth_map = {"official": 25, "authorised_provider": 20, "manual_upload": 10}
    auth_pts = auth_map.get(data.source_authenticity, 0)

    completeness_flags = (
        data.has_title,
        data.has_buyer,
        data.has_ref_no,
        data.has_sector,
        data.has_procurement_type,
        data.has_region_code,
        data.has_estimated_value,
    )
    comp_pts = round((sum(1 for flag in completeness_flags if flag) / len(completeness_flags)) * 20)

    doc_map = {"stored_hashed": 20, "link_only": 10, "none": 0}
    doc_pts = doc_map.get(data.doc_availability, 0)

    hours_since_check: float | None = None
    if data.last_verified_at is not None:
        last_dt = (
            data.last_verified_at
            if data.last_verified_at.tzinfo
            else data.last_verified_at.replace(tzinfo=UTC)
        )
        hours_since_check = max(0.0, (current - last_dt).total_seconds() / 3600.0)

    if data.submission_deadline_at is None:
        deadline_pts = 0
        reasons.append("Missing submission_deadline_at — capped at 65 and cannot be verified.")
    elif hours_since_check is not None and hours_since_check <= 48.0:
        deadline_pts = 20
    else:
        deadline_pts = 10
        reasons.append("Submission deadline present but last check is older than 48h.")

    dup_map = {"unique_or_high_conf": 10, "needs_review": 4, "unknown": 0}
    dup_pts = dup_map.get(data.duplicate_state, 0)
    if data.duplicate_state == "needs_review":
        reasons.append("Canonical duplicate group pending admin review.")

    if hours_since_check is None:
        fresh_pts = 0
    elif hours_since_check <= 24.0:
        fresh_pts = 5
    elif hours_since_check <= 72.0:
        fresh_pts = 3
    else:
        fresh_pts = 0

    total = auth_pts + comp_pts + doc_pts + deadline_pts + dup_pts + fresh_pts
    if data.submission_deadline_at is None:
        total = min(total, 65)

    if data.submission_deadline_at is None:
        status = "unverified" if total < 40 else "partial"
    elif total >= 80 and data.duplicate_state == "unique_or_high_conf" and auth_pts >= 20:
        status = "verified"
    elif total >= 45:
        status = "partial"
    else:
        status = "unverified"

    return QualityScoreResult(
        score=min(100, max(0, total)),
        verification_status=status,
        breakdown={
            "source_authenticity": auth_pts,
            "field_completeness": comp_pts,
            "document_availability": doc_pts,
            "deadline_verification": deadline_pts,
            "duplicate_confidence": dup_pts,
            "freshness": fresh_pts,
        },
        reasons=reasons,
    )
