"""Idempotent source ingestion pipeline with dedup, quality scoring, and telemetry."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from apps.api.services.data_quality import QualityInput, compute_quality_score
from apps.api.services.dedup import (
    DedupCandidate,
    compute_canonical_key,
    evaluate_duplicate_match,
    normalise_buyer_name,
    normalise_reference_no,
)
from apps.api.services.store import AppStore
from connectors.common.base import RawTenderRecord, SourceAccessPendingError, SourceConnector


def _record_to_candidate(record: dict[str, Any]) -> DedupCandidate:
    pub_raw = record.get("published_at")
    pub_year = datetime.fromisoformat(pub_raw).year if pub_raw else None
    dl_raw = record.get("submission_deadline_at")
    dl_dt = datetime.fromisoformat(dl_raw) if dl_raw else None
    return DedupCandidate(
        tender_id=record["id"],
        title=record["title"],
        normalised_ref_no=record.get("normalised_ref_no") or normalise_reference_no(record.get("reference_no")),
        normalised_buyer=normalise_buyer_name(record.get("buyer_name")),
        pub_year=pub_year,
        submission_deadline_at=dl_dt,
        doc_sha256=record.get("primary_doc_sha256"),
        canonical_group_id=record.get("canonical_group_id"),
    )


def run_ingestion(
    store: AppStore,
    connector: SourceConnector,
    *,
    since: datetime | None = None,
    source_authenticity: str = "official",
    is_demo: bool = False,
) -> dict[str, Any]:
    """Execute one idempotent ingestion run for a permitted SourceConnector."""
    started_at = datetime.now(UTC).isoformat()
    run_id = store.new_id()
    source_code = connector.source_code

    with store.lock:
        src = store.data_sources.get(source_code)
        if not src:
            run = {
                "id": run_id,
                "source_code": source_code,
                "status": "failed",
                "records_seen": 0,
                "records_inserted": 0,
                "records_updated": 0,
                "records_unchanged": 0,
                "error_message": f"Unknown data source '{source_code}' in register.",
                "started_at": started_at,
                "finished_at": datetime.now(UTC).isoformat(),
            }
            store.ingestion_runs.append(run)
            return run

        if not src.get("is_enabled") or src.get("compliance_status") != "approved":
            run = {
                "id": run_id,
                "source_code": source_code,
                "status": "skipped_disabled",
                "records_seen": 0,
                "records_inserted": 0,
                "records_updated": 0,
                "records_unchanged": 0,
                "error_message": (
                    f"Source '{source_code}' is disabled (compliance_status={src.get('compliance_status')})."
                ),
                "started_at": started_at,
                "finished_at": datetime.now(UTC).isoformat(),
            }
            store.ingestion_runs.append(run)
            return run

    try:
        raw_records: list[RawTenderRecord] = connector.fetch_recent_tenders(since=since)
    except SourceAccessPendingError as exc:
        return _finish_run(store, run_id, source_code, "skipped_disabled", started_at, error=str(exc))
    except (OSError, ValueError, RuntimeError, KeyError, TypeError) as exc:
        return _finish_run(store, run_id, source_code, "failed", started_at, error=str(exc))

    inserted = 0
    updated = 0
    unchanged = 0

    with store.lock:
        for raw in raw_records:
            src_key = (raw.source_code, raw.source_tender_id)
            existing_link = store.tender_sources.get(src_key)

            if existing_link:
                if existing_link["payload_sha256"] == raw.payload_sha256:
                    existing_link["last_checked_at"] = raw.fetched_at.isoformat()
                    tender = store.tenders[existing_link["tender_id"]]
                    tender["last_verified_at"] = raw.fetched_at.isoformat()
                    qres = compute_quality_score(
                        _quality_input_for(tender, source_authenticity=source_authenticity, is_demo=is_demo),
                        now=raw.fetched_at,
                    )
                    tender["quality_score"] = qres.score
                    tender["verification_status"] = qres.verification_status
                    unchanged += 1
                    continue

                # Payload changed: update tender metadata & record deadline/status event if changed.
                tender = store.tenders[existing_link["tender_id"]]
                old_dl = tender.get("submission_deadline_at")
                new_dl = raw.submission_deadline_at.isoformat() if raw.submission_deadline_at else None
                if old_dl != new_dl:
                    store.tender_events.setdefault(tender["id"], []).append(
                        {
                            "id": store.new_id(),
                            "event_type": "deadline_change",
                            "field_name": "submission_deadline_at",
                            "old_value": old_dl,
                            "new_value": new_dl,
                            "source_page": None,
                            "summary": f"Source '{raw.source_code}' updated submission deadline.",
                            "detected_at": raw.fetched_at.isoformat(),
                        }
                    )
                _apply_raw_to_tender(tender, raw, is_demo=is_demo)
                existing_link["payload_sha256"] = raw.payload_sha256
                existing_link["raw_payload"] = raw.raw_payload
                existing_link["last_checked_at"] = raw.fetched_at.isoformat()
                qres = compute_quality_score(
                    _quality_input_for(tender, source_authenticity=source_authenticity, is_demo=is_demo),
                    now=raw.fetched_at,
                )
                tender["quality_score"] = qres.score
                tender["verification_status"] = qres.verification_status
                updated += 1
                continue

            # New record from this source: run conservative dedup against non-demo/matching pool.
            norm_ref = normalise_reference_no(raw.reference_no)
            norm_buyer = normalise_buyer_name(raw.buyer_name)
            pub_year = raw.published_at.year if raw.published_at else None
            new_id = store.new_id()

            incoming_cand = DedupCandidate(
                tender_id=new_id,
                title=raw.title,
                normalised_ref_no=norm_ref,
                normalised_buyer=norm_buyer,
                pub_year=pub_year,
                submission_deadline_at=raw.submission_deadline_at,
                doc_sha256=raw.raw_payload.get("doc_sha256"),
            )
            existing_cands = [_record_to_candidate(t) for t in store.tenders.values()]
            dedup = evaluate_duplicate_match(incoming_cand, existing_cands)

            canon_key = compute_canonical_key(
                normalised_ref=norm_ref,
                normalised_buyer=norm_buyer,
                pub_year=pub_year,
                fallback_source_key=f"{raw.source_code}:{raw.source_tender_id}",
            )
            if dedup.auto_group and dedup.canonical_group_id:
                group_id = dedup.canonical_group_id
                dup_state = "unique_or_high_conf"
            elif dedup.needs_admin_review:
                group_id = store.new_id()
                store.canonical_groups[group_id] = {
                    "id": group_id,
                    "canonical_key": f"{canon_key}-rev-{new_id[:6]}",
                    "confidence": dedup.confidence,
                    "match_method": dedup.match_method,
                    "needs_admin_review": True,
                    "candidate_tender_ids": [dedup.matched_tender_id, new_id],
                    "resolved_by": None,
                    "resolved_at": None,
                    "created_at": raw.fetched_at.isoformat(),
                }
                dup_state = "needs_review"
            else:
                group_id = store.new_id()
                store.canonical_groups[group_id] = {
                    "id": group_id,
                    "canonical_key": canon_key,
                    "confidence": 1.0,
                    "match_method": "unique",
                    "needs_admin_review": False,
                    "candidate_tender_ids": [new_id],
                    "resolved_by": None,
                    "resolved_at": None,
                    "created_at": raw.fetched_at.isoformat(),
                }
                dup_state = "unique_or_high_conf"

            payload = raw.raw_payload
            tender: dict[str, Any] = {
                "id": new_id,
                "canonical_group_id": group_id,
                "normalised_ref_no": norm_ref,
                "source_code": raw.source_code,
                "official_url": raw.source_url,
                "country_code": str(payload.get("country_code", "IN")).upper(),
                "currency_code": str(payload.get("currency_code", "INR")).upper(),
                "status": str(payload.get("status", "active")),
                "duplicate_state": dup_state,
                "primary_doc_sha256": payload.get("doc_sha256"),
                "is_demo": is_demo,
            }
            _apply_raw_to_tender(tender, raw, is_demo=is_demo)
            qres = compute_quality_score(
                _quality_input_for(tender, source_authenticity=source_authenticity, is_demo=is_demo),
                now=raw.fetched_at,
            )
            tender["quality_score"] = qres.score
            tender["verification_status"] = qres.verification_status

            store.tenders[new_id] = tender
            store.tender_requirements.setdefault(new_id, [])
            store.tender_events.setdefault(new_id, [])
            store.tender_sources[src_key] = {
                "tender_id": new_id,
                "source_code": raw.source_code,
                "source_tender_id": raw.source_tender_id,
                "source_url": raw.source_url,
                "payload_sha256": raw.payload_sha256,
                "raw_payload": raw.raw_payload,
                "first_seen_at": raw.fetched_at.isoformat(),
                "last_checked_at": raw.fetched_at.isoformat(),
            }
            inserted += 1

    return _finish_run(
        store,
        run_id,
        source_code,
        "succeeded",
        started_at,
        seen=len(raw_records),
        inserted=inserted,
        updated=updated,
        unchanged=unchanged,
    )


def _apply_raw_to_tender(tender: dict[str, Any], raw: RawTenderRecord, *, is_demo: bool) -> None:
    payload = raw.raw_payload
    tender["title"] = raw.title
    tender["reference_no"] = raw.reference_no
    tender["normalised_ref_no"] = normalise_reference_no(raw.reference_no)
    tender["buyer_name"] = raw.buyer_name or "Unknown Buyer"
    tender["description"] = payload.get("description")
    tender["sector"] = payload.get("sector") or "other"
    tender["procurement_type"] = payload.get("procurement_type") or "services"
    tender["region_code"] = raw.region_code or payload.get("region_code") or "IN-CENTRAL"
    tender["estimated_value"] = payload.get("estimated_value")
    tender["emd_amount"] = payload.get("emd_amount")
    tender["tender_fee"] = payload.get("tender_fee")
    tender["published_at"] = raw.published_at.isoformat() if raw.published_at else None
    tender["pre_bid_at"] = payload.get("pre_bid_at")
    tender["submission_deadline_at"] = (
        raw.submission_deadline_at.isoformat() if raw.submission_deadline_at else None
    )
    tender["last_verified_at"] = raw.fetched_at.isoformat()
    tender["is_demo"] = is_demo


def _quality_input_for(
    tender: dict[str, Any],
    *,
    source_authenticity: str,
    is_demo: bool,
) -> QualityInput:
    dl_raw = tender.get("submission_deadline_at")
    ver_raw = tender.get("last_verified_at")
    doc_avail = "stored_hashed" if tender.get("primary_doc_sha256") else "link_only"
    return QualityInput(
        source_authenticity=source_authenticity,
        has_title=bool(tender.get("title")),
        has_buyer=bool(tender.get("buyer_name") and tender.get("buyer_name") != "Unknown Buyer"),
        has_ref_no=bool(tender.get("reference_no")),
        has_sector=bool(tender.get("sector") and tender.get("sector") != "other"),
        has_procurement_type=bool(tender.get("procurement_type")),
        has_region_code=bool(tender.get("region_code")),
        has_estimated_value=tender.get("estimated_value") is not None,
        doc_availability=doc_avail,
        submission_deadline_at=datetime.fromisoformat(dl_raw) if dl_raw else None,
        last_verified_at=datetime.fromisoformat(ver_raw) if ver_raw else None,
        duplicate_state=tender.get("duplicate_state", "unique_or_high_conf"),
        is_demo=is_demo,
    )


def _finish_run(
    store: AppStore,
    run_id: str,
    source_code: str,
    status: str,
    started_at: str,
    *,
    seen: int = 0,
    inserted: int = 0,
    updated: int = 0,
    unchanged: int = 0,
    error: str | None = None,
) -> dict[str, Any]:
    run = {
        "id": run_id,
        "source_code": source_code,
        "status": status,
        "records_seen": seen,
        "records_inserted": inserted,
        "records_updated": updated,
        "records_unchanged": unchanged,
        "error_message": error,
        "started_at": started_at,
        "finished_at": datetime.now(UTC).isoformat(),
    }
    with store.lock:
        store.ingestion_runs.append(run)
        src = store.data_sources.get(source_code)
        if src:
            src["last_run_at"] = run["finished_at"]
            src["last_run_status"] = status
            if status == "failed":
                src["consecutive_failures"] = int(src.get("consecutive_failures", 0)) + 1
            elif status == "succeeded":
                src["consecutive_failures"] = 0
    return run
