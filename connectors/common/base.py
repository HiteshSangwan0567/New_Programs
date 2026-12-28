"""Source-independent connector interface and compliance guardrails."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


class SourceAccessPendingError(RuntimeError):
    """Raised when a connector is invoked before terms review/enablement."""


@dataclass(frozen=True)
class RawTenderRecord:
    source_code: str
    source_tender_id: str
    source_url: str
    title: str
    reference_no: str | None
    buyer_name: str | None
    region_code: str | None
    published_at: datetime | None
    submission_deadline_at: datetime | None
    fetched_at: datetime
    payload_sha256: str
    raw_payload: dict[str, Any] = field(default_factory=dict)


class SourceConnector(ABC):
    """Contract every procurement portal adapter must implement."""

    source_code: str
    official_url: str
    min_request_interval_sec: float = 5.0

    def __init__(self, *, enabled: bool = False, compliance_approved: bool = False) -> None:
        self.enabled = enabled
        self.compliance_approved = compliance_approved

    def ensure_permitted(self) -> None:
        """Fail closed unless both feature flag and compliance sign-off are true."""
        if not self.compliance_approved or not self.enabled:
            raise SourceAccessPendingError(
                f"Connector '{self.source_code}' is disabled pending legal/access review "
                "in docs/04_DATA_SOURCE_REGISTER.md."
            )

    @abstractmethod
    def fetch_recent_tenders(self, *, since: datetime | None = None) -> list[RawTenderRecord]:
        """Retrieve permitted tender metadata records without bypassing access controls."""

    @abstractmethod
    def check_tender_updates(self, source_tender_id: str) -> RawTenderRecord | None:
        """Re-check a single tender for corrigenda or deadline updates if permitted."""
