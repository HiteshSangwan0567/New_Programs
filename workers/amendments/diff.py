"""Deterministic tender amendment/corrigendum diffing and subscriber alert enqueueing."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from apps.api.services.store import AppStore

WATCHED_FIELDS = (
    ("submission_deadline_at", "deadline_change", "Submission deadline changed"),
    ("pre_bid_at", "deadline_change", "Pre-bid date changed"),
    ("emd_amount", "emd_change", "EMD amount revised"),
    ("tender_fee", "fee_change", "Tender fee revised"),
    ("status", "status_change", "Tender status changed"),
)


def diff_tender_versions(
    previous: dict[str, Any],
    updated: dict[str, Any],
    *,
    previous_doc_id: str | None = None,
    new_doc_id: str | None = None,
    detected_at: str | None = None,
) -> list[dict[str, Any]]:
    """Compare two tender snapshots and emit structured tender_events for changed fields."""
    timestamp = detected_at or datetime.now(UTC).isoformat()
    events: list[dict[str, Any]] = []

    for field_name, event_type, label in WATCHED_FIELDS:
        old_val = previous.get(field_name)
        new_val = updated.get(field_name)
        if old_val != new_val:
            events.append(
                {
                    "field_name": field_name,
                    "event_type": event_type,
                    "old_value": old_val,
                    "new_value": new_val,
                    "previous_doc_id": previous_doc_id,
                    "new_doc_id": new_doc_id,
                    "source_page": None,
                    "summary": f"{label}: {old_val!r} -> {new_val!r}",
                    "detected_at": timestamp,
                }
            )
    return events


def record_amendments_and_notify(
    store: AppStore,
    tender_id: str,
    diff_events: list[dict[str, Any]],
) -> int:
    """Persist amendment events and enqueue idempotent notifications for saved-tender subscribers."""
    if not diff_events:
        return 0
    created_notifs = 0
    with store.lock:
        tender = store.tenders.get(tender_id)
        if not tender:
            return 0
        subscribers = [
            s for s in store.saved_tenders.values() if s["tender_id"] == tender_id
        ]
        for ev in diff_events:
            ev_id = store.new_id()
            full_ev = {"id": ev_id, **ev}
            store.tender_events.setdefault(tender_id, []).append(full_ev)

            for sub in subscribers:
                user_id = sub.get("assigned_to")
                if not user_id:
                    continue
                dedup_key = f"amend:{user_id}:{tender_id}:{ev['field_name']}:{ev['new_value']}"
                if dedup_key in store.notification_dedup_keys:
                    continue
                store.notification_dedup_keys.add(dedup_key)
                nid = store.new_id()
                store.notifications[nid] = {
                    "id": nid,
                    "organisation_id": sub["organisation_id"],
                    "user_id": user_id,
                    "tender_id": tender_id,
                    "event_id": ev_id,
                    "channel": "email",
                    "notification_type": "amendment",
                    "title": f"Amendment detected: {tender['title']}",
                    "body": ev["summary"],
                    "status": "pending",
                    "dedup_key": dedup_key,
                    "sent_at": None,
                    "read_at": None,
                    "created_at": ev["detected_at"],
                }
                created_notifs += 1
    return created_notifs
