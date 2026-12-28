# BidSutra Source Connectors (`connectors/`)

Source-independent adapter layer. Every portal integration implements `SourceConnector` from [`common/base.py`](common/base.py) and **must** have an approved entry in [`docs/04_DATA_SOURCE_REGISTER.md`](../docs/04_DATA_SOURCE_REGISTER.md) before activation.

## Non-Negotiable Compliance Rules

1. Never invent undocumented APIs or bypass authentication, CAPTCHAs, rate limits, or robots/access controls.
2. Always persist `source_id`, `source_url`, `source_reference_no`, `raw_payload`, `checksum`, and `fetched_at`.
3. Never treat a publicly viewable page as permission for bulk scraping or commercial redistribution without checking terms.
4. Keep connector feature flags (`CPPP_CONNECTOR_ENABLED`, `MAHARASHTRA_CONNECTOR_ENABLED`) set to `false` until legal/access review completes.

## Included Adapters

- `common/base.py` — Typed connector contract, normalized record dataclasses, compliance errors.
- `cppp/adapter.py` — Stub adapter for Central Public Procurement Portal (CPPP / eProcure); disabled by default.
- `maharashtra/adapter.py` — Stub adapter for Maharashtra eTendering; disabled by default.
- `gem/` — Reserved for Phase 2.
