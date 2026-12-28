"""Canonical tender normalisation and conservative deduplication matcher.

Policy (docs/04_DATA_SOURCE_REGISTER.md):
- Exact document SHA-256 + matching buyer/ref -> confidence 1.00 (auto_group).
- Normalised ref no + normalised buyer + same publication year -> confidence 0.95 (auto_group).
- Normalised ref no + closing date within 7 days -> confidence 0.75 (needs_admin_review).
- Title similarity alone -> NEVER auto-merge; emits review candidate only.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import datetime

_BUYER_REPLACEMENTS = (
    (r"\bdept\.?\b", "department"),
    (r"\bgovt\.?\b", "government"),
    (r"\bcorp\.?\b", "corporation"),
    (r"\bmuni\.?\b", "municipal"),
    (r"\bltd\.?\b", "limited"),
    (r"\bpvt\.?\b", "private"),
)

_STOP_WORDS = {"the", "of", "for", "and", "in", "to", "a", "an", "on", "with", "demo"}


def normalise_reference_no(value: str | None) -> str:
    """Upper-case and retain only ASCII alphanumeric characters and '/'."""
    if not value:
        return ""
    cleaned = re.sub(r"[^A-Za-z0-9/]+", "", value.upper())
    return cleaned.strip("/")


def normalise_buyer_name(value: str | None) -> str:
    """Lower-case buyer name and expand common administrative abbreviations."""
    if not value:
        return ""
    text = value.lower()
    for pattern, repl in _BUYER_REPLACEMENTS:
        text = re.sub(pattern, repl, text)
    text = re.sub(r"[^a-z0-9\s]+", " ", text)
    return " ".join(text.split())


def title_token_similarity(title_a: str, title_b: str) -> float:
    """Simple deterministic Jaccard similarity over meaningful title tokens."""
    tokens_a = {t for t in re.findall(r"[a-z0-9]+", title_a.lower()) if t not in _STOP_WORDS}
    tokens_b = {t for t in re.findall(r"[a-z0-9]+", title_b.lower()) if t not in _STOP_WORDS}
    if not tokens_a or not tokens_b:
        return 0.0
    return len(tokens_a & tokens_b) / len(tokens_a | tokens_b)


def compute_canonical_key(
    *,
    normalised_ref: str,
    normalised_buyer: str,
    pub_year: int | None,
    fallback_source_key: str,
) -> str:
    """Build deterministic canonical key preserving uniqueness when metadata is sparse."""
    if normalised_ref and normalised_buyer and pub_year:
        raw = f"{normalised_ref}|{normalised_buyer}|{pub_year}"
    elif normalised_ref and normalised_buyer:
        raw = f"{normalised_ref}|{normalised_buyer}"
    else:
        raw = f"src|{fallback_source_key}"
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:20]
    return f"grp_{digest}"


@dataclass(frozen=True)
class DedupCandidate:
    tender_id: str
    title: str
    normalised_ref_no: str
    normalised_buyer: str
    pub_year: int | None
    submission_deadline_at: datetime | None
    doc_sha256: str | None = None
    canonical_group_id: str | None = None


@dataclass(frozen=True)
class DedupMatchDecision:
    matched_tender_id: str | None
    canonical_group_id: str | None
    confidence: float
    match_method: str  # doc_sha256 | ref_buyer_year | ref_closing | title_similarity | unique
    auto_group: bool
    needs_admin_review: bool


def evaluate_duplicate_match(
    incoming: DedupCandidate,
    existing: list[DedupCandidate],
) -> DedupMatchDecision:
    """Compare an incoming tender against existing canonical records without blind merging."""
    best_review: DedupMatchDecision | None = None

    for cand in existing:
        if cand.tender_id == incoming.tender_id:
            continue

        # Tier 1: Exact document SHA-256 + buyer or reference match.
        if (
            incoming.doc_sha256
            and cand.doc_sha256
            and incoming.doc_sha256 == cand.doc_sha256
            and (
                (incoming.normalised_buyer and incoming.normalised_buyer == cand.normalised_buyer)
                or (incoming.normalised_ref_no and incoming.normalised_ref_no == cand.normalised_ref_no)
            )
        ):
            return DedupMatchDecision(
                matched_tender_id=cand.tender_id,
                canonical_group_id=cand.canonical_group_id,
                confidence=1.0,
                match_method="doc_sha256",
                auto_group=True,
                needs_admin_review=False,
            )

        # Tier 2: Normalised ref no + buyer + same publication year.
        if (
            incoming.normalised_ref_no
            and incoming.normalised_ref_no == cand.normalised_ref_no
            and incoming.normalised_buyer
            and incoming.normalised_buyer == cand.normalised_buyer
            and incoming.pub_year is not None
            and incoming.pub_year == cand.pub_year
        ):
            return DedupMatchDecision(
                matched_tender_id=cand.tender_id,
                canonical_group_id=cand.canonical_group_id,
                confidence=0.95,
                match_method="ref_buyer_year",
                auto_group=True,
                needs_admin_review=False,
            )

        # Tier 3: Normalised ref no + closing date within 7 days -> admin review.
        if (
            incoming.normalised_ref_no
            and incoming.normalised_ref_no == cand.normalised_ref_no
            and incoming.submission_deadline_at is not None
            and cand.submission_deadline_at is not None
        ):
            delta_days = abs((incoming.submission_deadline_at - cand.submission_deadline_at).days)
            if delta_days <= 7:
                candidate_decision = DedupMatchDecision(
                    matched_tender_id=cand.tender_id,
                    canonical_group_id=cand.canonical_group_id,
                    confidence=0.75,
                    match_method="ref_closing",
                    auto_group=False,
                    needs_admin_review=True,
                )
                if not best_review or candidate_decision.confidence > best_review.confidence:
                    best_review = candidate_decision
                continue

        # Tier 4: High title similarity ONLY -> NEVER auto-merge; flag for admin QA.
        sim = title_token_similarity(incoming.title, cand.title)
        if sim >= 0.72:
            candidate_decision = DedupMatchDecision(
                matched_tender_id=cand.tender_id,
                canonical_group_id=cand.canonical_group_id,
                confidence=round(min(0.65, sim * 0.7), 3),
                match_method="title_similarity",
                auto_group=False,
                needs_admin_review=True,
            )
            if not best_review or candidate_decision.confidence > best_review.confidence:
                best_review = candidate_decision

    if best_review is not None:
        return best_review

    return DedupMatchDecision(
        matched_tender_id=None,
        canonical_group_id=None,
        confidence=1.0,
        match_method="unique",
        auto_group=False,
        needs_admin_review=False,
    )
