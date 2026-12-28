"""Public health and source coverage disclosure routes."""

from __future__ import annotations

import psycopg
from fastapi import APIRouter

from apps.api.config import get_settings
from apps.api.services.postgres_store import get_postgres_repo

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check() -> dict:
    """Liveness endpoint returning Milestone 8 service metadata and live DB status."""
    settings = get_settings()
    pg = get_postgres_repo(settings.database_url)
    db_status: dict | None = None
    storage_mode = "in_memory_demo"
    if pg is not None:
        try:
            db_status = pg.ping()
            storage_mode = "postgres_live"
        except (psycopg.Error, OSError, ValueError) as exc:
            db_status = {"ok": False, "error": type(exc).__name__}
            storage_mode = "postgres_error"
    return {
        "status": "ok" if (db_status is None or db_status.get("ok")) else "degraded",
        "service": settings.app_name,
        "version": settings.version,
        "env": settings.app_env,
        "milestone": 8,
        "storage_mode": storage_mode,
        "database": db_status,
        "demo_data_enabled": settings.enable_demo_data,
    }


@router.get("/sources")
def list_sources_summary() -> dict:
    """Honest disclosure of v1 data source status (matches docs/04_DATA_SOURCE_REGISTER.md)."""
    settings = get_settings()
    return {
        "coverage_note": (
            "BidSutra launches with Maharashtra eTender and Central Government (CPPP). "
            "Automated ingestion remains disabled until portal terms review completes."
        ),
        "sources": [
            {
                "code": "cppp",
                "name": "Central Public Procurement Portal (CPPP / eProcure)",
                "official_url": "https://eprocure.gov.in",
                "compliance_status": "pending_review",
                "enabled": settings.cppp_connector_enabled,
            },
            {
                "code": "maharashtra",
                "name": "Maharashtra eTendering Portal",
                "official_url": "https://mahatenders.gov.in",
                "compliance_status": "pending_review",
                "enabled": settings.maharashtra_connector_enabled,
            },
        ],
    }
