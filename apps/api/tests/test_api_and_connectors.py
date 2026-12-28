"""Unit tests for FastAPI app routes and fail-closed connector stubs."""

from __future__ import annotations

import pytest

from apps.api.main import app
from apps.api.routers.health import health_check, list_sources_summary
from connectors.common.base import SourceAccessPendingError
from connectors.cppp.adapter import CpppConnector
from connectors.maharashtra.adapter import MaharashtraConnector


def test_health_and_sources_routes_registered() -> None:
    paths = set(app.openapi()["paths"].keys())
    for expected in (
        "/api/v1/health",
        "/api/v1/sources",
        "/api/v1/auth/profile",
        "/api/v1/auth/me",
        "/api/v1/organisations",
        "/api/v1/companies",
        "/api/v1/tenders",
        "/api/v1/tenders/{tender_id}/documents",
        "/api/v1/saved-tenders",
        "/api/v1/calendar",
        "/api/v1/billing/plans",
        "/api/v1/admin/sources/status",
        "/api/v1/admin/sources/{code}/trigger",
        "/api/v1/admin/ingestion-runs",
        "/api/v1/admin/dedup-review",
        "/api/v1/admin/dedup-review/{group_id}/resolve",
    ):
        assert expected in paths


def test_health_payload() -> None:
    payload = health_check()
    assert payload["status"] == "ok"
    assert payload["service"] == "BidSutra"
    assert payload["milestone"] == 9
    assert payload["storage_mode"] in {"in_memory_demo", "postgres_live", "postgres_configured"}


def test_sources_payload_defaults_disabled() -> None:
    payload = list_sources_summary()
    codes = {s["code"] for s in payload["sources"]}
    assert codes == {"cppp", "maharashtra"}
    for src in payload["sources"]:
        assert src["compliance_status"] == "pending_review"
        assert src["enabled"] is False


def test_connectors_fail_closed_before_compliance_approval() -> None:
    with pytest.raises(SourceAccessPendingError):
        CpppConnector().fetch_recent_tenders()
    with pytest.raises(SourceAccessPendingError):
        MaharashtraConnector().fetch_recent_tenders()
    with pytest.raises(SourceAccessPendingError):
        CpppConnector(enabled=True, compliance_approved=False).check_tender_updates("123")


def test_production_env_requires_database_url(monkeypatch: pytest.MonkeyPatch) -> None:
    from apps.api.main import create_app

    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(RuntimeError, match="DATABASE_URL is required"):
        create_app()
