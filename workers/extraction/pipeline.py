"""Multi-stage tender document intelligence utilities (Milestone 4).

Provides:
- Deterministic document classification heuristics (NIT/RFP/BOQ/CORRIGENDUM/ELIGIBILITY/ANNEXURE).
- Indian monetary unit normalisation ('2.5 Crore' -> 25_000_000, '5 Lakh' -> 500_000).
- Provider-abstracted LLM extraction protocol with SHA-256 caching & INR monthly budget breaker.
- Version/corrigendum conflict detector.
- Honest PDF/OCR reader boundary (PyMuPDF/Tesseract optional; never fabricates text).
"""

from __future__ import annotations

import hashlib
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from apps.api.schemas.extraction import ConflictItem, ConflictValue, TenderExtraction


class LlmProviderNotConfiguredError(RuntimeError):
    """Raised when extraction runs without a configured LLM API provider."""


class BudgetExceededError(RuntimeError):
    """Raised when monthly LLM expenditure would exceed LLM_MONTHLY_BUDGET_INR."""


@dataclass(frozen=True)
class PageText:
    page_number: int  # 1-indexed
    text: str
    is_ocr: bool = False


def classify_document(file_name: str, first_pages_text: str) -> tuple[str, float, str]:
    """Deterministic pre-LLM classifier per ai/prompts/classification_v1.md."""
    haystack = f"{file_name} {first_pages_text[:2500]}".lower()
    if any(k in haystack for k in ("corrigendum", "addendum", "amendment", "extension notice")):
        return ("CORRIGENDUM", 0.9, "Filename or opening page cites amendment/corrigendum.")
    if any(k in haystack for k in ("bill of quantities", "boq", "price schedule", "schedule of rates")):
        return ("BOQ", 0.85, "Contains BOQ/price schedule indicators.")
    if any(k in haystack for k in ("notice inviting tender", "e-tender notice", "short tender notice", "nit")):
        return ("NIT", 0.85, "Contains Notice Inviting Tender markers.")
    if any(k in haystack for k in ("pre-qualification", "eligibility criteria", "qualification criteria")):
        return ("ELIGIBILITY", 0.78, "Contains pre-qualification/eligibility markers.")
    if any(k in haystack for k in ("annexure", "format for", "proforma", "undertaking")):
        return ("ANNEXURE", 0.75, "Contains annexure/declaration form markers.")
    if any(k in haystack for k in ("request for proposal", "rfp", "bidding document", "terms of reference")):
        return ("RFP", 0.82, "Contains RFP/TOR markers.")
    return ("OTHER", 0.4, "No confident deterministic classification match.")


_INR_PATTERN = re.compile(
    r"(?:inr|rs\.?|₹)\s*([0-9][0-9,]*(?:\.[0-9]+)?)\s*(crores?|cr\.?|lakhs?|lacs?|l\.?)?",
    re.IGNORECASE,
)


def parse_indian_amount_inr(text: str) -> float | None:
    """Parse explicit INR amounts including Lakh/Crore suffixes; returns None if absent."""
    match = _INR_PATTERN.search(text)
    if not match:
        return None
    raw_num = match.group(1).replace(",", "")
    try:
        amount = float(raw_num)
    except ValueError:
        return None
    unit = (match.group(2) or "").lower().rstrip(".")
    if unit in {"crore", "crores", "cr"}:
        return round(amount * 10_000_000, 2)
    if unit in {"lakh", "lakhs", "lac", "lacs", "l"}:
        return round(amount * 100_000, 2)
    return round(amount, 2)


def extraction_cache_key(*, doc_sha256: str, prompt_version: str, model: str) -> str:
    raw = f"{doc_sha256}|{prompt_version}|{model}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class ExtractionProvider(ABC):
    """Provider-abstracted LLM structured-extraction interface."""

    provider_name: str
    model_name: str

    @abstractmethod
    def extract_structured(
        self,
        *,
        tender_id: str,
        pages: list[PageText],
        doc_sha256: str,
        prompt_version: str,
    ) -> dict[str, Any]:
        """Return candidate extraction dict conforming to ai/extraction/schema.json."""


class UnconfiguredExtractionProvider(ExtractionProvider):
    """Honest default adapter refusing to fabricate extractions without API credentials."""

    provider_name = "unconfigured"
    model_name = "none"

    def extract_structured(
        self,
        *,
        tender_id: str,
        pages: list[PageText],
        doc_sha256: str,
        prompt_version: str,
    ) -> dict[str, Any]:
        _ = (tender_id, pages, doc_sha256, prompt_version)
        raise LlmProviderNotConfiguredError(
            "LLM extraction provider is not configured (set LLM_PROVIDER, LLM_MODEL_EXTRACTION, and LLM_API_KEY)."
        )


def detect_conflicts(
    previous: TenderExtraction,
    updated: TenderExtraction,
    *,
    previous_label: str = "previous_version",
    updated_label: str = "corrigendum",
) -> list[ConflictItem]:
    """Compare two validated extractions and emit structured conflicts for differing critical fields."""
    conflicts: list[ConflictItem] = []

    monetary_fields = ("estimated_value", "emd", "tender_fee", "pbg_percent")
    for name in monetary_fields:
        prev_f = getattr(previous.financial, name)
        upd_f = getattr(updated.financial, name)
        if prev_f.value is not None and upd_f.value is not None and prev_f.value != upd_f.value:
            conflicts.append(
                ConflictItem(
                    field_path=f"financial.{name}",
                    description=f"{name} differs between {previous_label} and {updated_label}.",
                    values_seen=[
                        ConflictValue(value=prev_f.value, source_label=previous_label, evidence_page=prev_f.evidence_page),
                        ConflictValue(value=upd_f.value, source_label=updated_label, evidence_page=upd_f.evidence_page),
                    ],
                    severity="critical" if name in {"emd", "estimated_value"} else "high",
                )
            )

    date_fields = ("pre_bid_date", "query_deadline", "submission_deadline", "opening_date")
    for name in date_fields:
        prev_d = getattr(previous.dates, name)
        upd_d = getattr(updated.dates, name)
        if prev_d.value is not None and upd_d.value is not None and prev_d.value != upd_d.value:
            conflicts.append(
                ConflictItem(
                    field_path=f"dates.{name}",
                    description=f"{name} differs between {previous_label} and {updated_label}.",
                    values_seen=[
                        ConflictValue(value=prev_d.value, source_label=previous_label, evidence_page=prev_d.evidence_page),
                        ConflictValue(value=upd_d.value, source_label=updated_label, evidence_page=upd_d.evidence_page),
                    ],
                    severity="critical" if name == "submission_deadline" else "high",
                )
            )

    return conflicts


@dataclass
class BudgetTracker:
    monthly_budget_inr: float
    spent_inr: float = 0.0
    history: list[dict[str, Any]] = field(default_factory=list)

    def ensure_within_budget(self, estimated_cost_inr: float) -> None:
        if self.spent_inr + estimated_cost_inr > self.monthly_budget_inr:
            raise BudgetExceededError(
                f"LLM budget breaker triggered: spent ₹{self.spent_inr:.2f} + "
                f"est ₹{estimated_cost_inr:.2f} > cap ₹{self.monthly_budget_inr:.2f}."
            )

    def record(self, *, cache_key: str, cost_inr: float) -> None:
        self.spent_inr += cost_inr
        self.history.append({"cache_key": cache_key, "cost_inr": cost_inr})


def run_extraction_pipeline(
    *,
    tender_id: str,
    pages: list[PageText],
    doc_sha256: str,
    provider: ExtractionProvider,
    cache: dict[str, dict[str, Any]],
    budget: BudgetTracker,
    prompt_version: str = "extraction_v1",
    estimated_cost_inr: float = 4.0,
    previous_extraction: TenderExtraction | None = None,
) -> tuple[TenderExtraction, bool]:
    """Run cached, budget-checked, schema-validated extraction. Returns (model, cache_hit)."""
    key = extraction_cache_key(
        doc_sha256=doc_sha256,
        prompt_version=prompt_version,
        model=provider.model_name,
    )
    if key in cache:
        parsed = TenderExtraction.model_validate(cache[key])
        return (parsed, True)

    budget.ensure_within_budget(estimated_cost_inr)
    raw_output = provider.extract_structured(
        tender_id=tender_id,
        pages=pages,
        doc_sha256=doc_sha256,
        prompt_version=prompt_version,
    )
    validated = TenderExtraction.model_validate(raw_output)

    # OCR pages lower confidence ceiling by 0.10 per docs/05_AI_EXTRACTION_SPEC.md.
    if any(p.is_ocr for p in pages) and validated.confidence > 0.85:
        validated = validated.model_copy(
            update={
                "confidence": round(min(validated.confidence, 0.85), 3),
                "warnings": [*validated.warnings, "OCR used on one or more pages; confidence capped at 0.85."],
            }
        )

    if previous_extraction is not None:
        new_conflicts = detect_conflicts(previous_extraction, validated)
        if new_conflicts:
            validated = validated.model_copy(
                update={"conflicts": [*validated.conflicts, *new_conflicts]}
            )

    cache[key] = validated.model_dump(mode="json")
    budget.record(cache_key=key, cost_inr=estimated_cost_inr)
    return (validated, False)
