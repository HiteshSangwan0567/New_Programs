"""Unit tests for Pydantic TenderExtraction model and non-inference invariants."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from apps.api.schemas.extraction import TenderExtraction

SAMPLE_PATH = Path(__file__).resolve().parents[3] / "ai" / "extraction" / "sample_extraction_demo.json"


def _load_sample() -> dict:
    return json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))


def test_demo_sample_validates_cleanly() -> None:
    parsed = TenderExtraction.model_validate(_load_sample())
    assert parsed.is_demo is True
    assert parsed.financial.emd.value is None
    assert "financial.emd" in parsed.missing_fields
    assert "dates.submission_deadline" in parsed.missing_fields


def test_financial_value_without_evidence_page_rejected() -> None:
    data = _load_sample()
    data["financial"]["emd"] = {
        "value": 500000,
        "raw_text": "EMD ₹5 Lakh",
        "evidence_page": None,
        "clause_ref": "NIT 1.4",
        "confidence": 0.9,
    }
    with pytest.raises(ValidationError, match="evidence_page"):
        TenderExtraction.model_validate(data)


def test_mandatory_requirement_without_evidence_page_rejected() -> None:
    data = copy.deepcopy(_load_sample())
    data["requirements"][0]["evidence_page"] = None
    with pytest.raises(ValidationError, match="evidence_page"):
        TenderExtraction.model_validate(data)


def test_date_inversion_emits_warning() -> None:
    data = _load_sample()
    data["dates"]["publication_date"] = {
        "value": "2026-06-20T10:00:00+05:30",
        "raw_text": "20 June 2026",
        "evidence_page": 1,
        "clause_ref": "NIT",
        "has_explicit_time": True,
        "confidence": 0.95,
    }
    data["dates"]["submission_deadline"] = {
        "value": "2026-06-10T17:00:00+05:30",
        "raw_text": "10 June 2026",
        "evidence_page": 1,
        "clause_ref": "NIT",
        "has_explicit_time": True,
        "confidence": 0.95,
    }
    parsed = TenderExtraction.model_validate(data)
    assert any("Date inversion" in w for w in parsed.warnings)
