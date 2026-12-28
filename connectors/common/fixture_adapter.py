"""Contract-testing and permitted manual-export connector adapter.

Used exclusively for automated tests and explicitly permitted local JSON exports.
Never bypasses portal terms, auth, or CAPTCHAs.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from connectors.common.base import RawTenderRecord, SourceConnector


def compute_payload_sha256(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


class FixtureConnector(SourceConnector):
    """Loads pre-supplied tender dicts (for tests or permitted manual JSON exports)."""

    def __init__(
        self,
        *,
        source_code: str,
        official_url: str,
        records: list[dict[str, Any]],
        enabled: bool = True,
        compliance_approved: bool = True,
    ) -> None:
        super().__init__(enabled=enabled, compliance_approved=compliance_approved)
        self.source_code = source_code
        self.official_url = official_url
        self._records = records

    @classmethod
    def from_json_file(
        cls,
        path: Path,
        *,
        source_code: str,
        official_url: str,
        compliance_approved: bool = False,
    ) -> FixtureConnector:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, list):
            raise TypeError("Expected a JSON array of tender records.")
        return cls(
            source_code=source_code,
            official_url=official_url,
            records=data,
            enabled=compliance_approved,
            compliance_approved=compliance_approved,
        )

    def _to_raw(self, item: dict[str, Any]) -> RawTenderRecord:
        fetched = datetime.now(UTC)
        pub = datetime.fromisoformat(item["published_at"]) if item.get("published_at") else None
        dl = (
            datetime.fromisoformat(item["submission_deadline_at"])
            if item.get("submission_deadline_at")
            else None
        )
        return RawTenderRecord(
            source_code=self.source_code,
            source_tender_id=str(item["source_tender_id"]),
            source_url=str(item.get("source_url") or self.official_url),
            title=str(item["title"]),
            reference_no=item.get("reference_no"),
            buyer_name=item.get("buyer_name"),
            region_code=item.get("region_code"),
            published_at=pub,
            submission_deadline_at=dl,
            fetched_at=fetched,
            payload_sha256=compute_payload_sha256(item),
            raw_payload=item,
        )

    def fetch_recent_tenders(self, *, since: datetime | None = None) -> list[RawTenderRecord]:
        self.ensure_permitted()
        out = [self._to_raw(item) for item in self._records]
        if since is not None:
            out = [r for r in out if r.published_at is None or r.published_at >= since]
        return out

    def check_tender_updates(self, source_tender_id: str) -> RawTenderRecord | None:
        self.ensure_permitted()
        for item in self._records:
            if str(item["source_tender_id"]) == source_tender_id:
                return self._to_raw(item)
        return None
