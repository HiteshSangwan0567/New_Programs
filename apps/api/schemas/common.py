"""Shared API models and canonical enums."""

from __future__ import annotations

from enum import StrEnum


class MemberRole(StrEnum):
    OWNER = "owner"
    ADMIN = "admin"
    MEMBER = "member"
    VIEWER = "viewer"


class RequirementStatus(StrEnum):
    PASS = "PASS"
    FAIL = "FAIL"
    UNKNOWN = "UNKNOWN"
    REVIEW = "REVIEW"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class AssessmentDecision(StrEnum):
    POTENTIAL_MATCH = "POTENTIAL_MATCH"
    HUMAN_REVIEW_REQUIRED = "HUMAN_REVIEW_REQUIRED"
    NOT_ELIGIBLE_ON_KNOWN_CRITERIA = "NOT_ELIGIBLE_ON_KNOWN_CRITERIA"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"


class ProcurementType(StrEnum):
    GOODS = "goods"
    WORKS = "works"
    SERVICES = "services"
    CONSULTANCY = "consultancy"
