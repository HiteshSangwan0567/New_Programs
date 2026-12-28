"""Public health and source coverage disclosure routes."""

from __future__ import annotations

from fastapi import APIRouter

from apps.api.config import get_settings

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check() -> dict:
    """Liveness endpoint returning Milestone 1 service metadata."""
    settings = get_settings()
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.version,
        "env": settings.app_env,
        "milestone": 6,
        "storage_mode": "in_memory_demo" if not settings.database_url else "postgres_configured",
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
