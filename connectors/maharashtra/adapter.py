"""Maharashtra eTendering connector stub (disabled pending terms review)."""

from __future__ import annotations

from datetime import datetime

from connectors.common.base import RawTenderRecord, SourceConnector


class MaharashtraConnector(SourceConnector):
    source_code = "maharashtra"
    official_url = "https://mahatenders.gov.in"

    def fetch_recent_tenders(self, *, since: datetime | None = None) -> list[RawTenderRecord]:
        self.ensure_permitted()
        raise NotImplementedError(
            "Maharashtra eTender ingestion is not implemented yet. Verify permitted access "
            "method in docs/04_DATA_SOURCE_REGISTER.md first."
        )

    def check_tender_updates(self, source_tender_id: str) -> RawTenderRecord | None:
        self.ensure_permitted()
        raise NotImplementedError("Maharashtra eTender update check pending permitted access.")
