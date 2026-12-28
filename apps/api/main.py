"""BidSutra FastAPI entrypoint (Milestone 1 modular monolith skeleton)."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from apps.api.config import get_settings
from apps.api.routers import (
    admin,
    analysis,
    auth,
    billing,
    companies,
    health,
    intelligence,
    notifications,
    organisations,
    tenders,
)


def create_app() -> FastAPI:
    settings = get_settings()
    if settings.app_env.lower() == "production" and not settings.database_url:
        raise RuntimeError(
            "DATABASE_URL is required when APP_ENV=production; refusing in_memory_demo fallback."
        )
    application = FastAPI(
        title=f"{settings.app_name} API",
        version=settings.version,
        description=(
            "BidSutra — Indian Tender Intelligence & Bid Readiness SaaS API. "
            "Milestone 9: 48/48 API operations wired to PostgreSQL + fail-closed production guard."
        ),
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_allowed_origins),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.include_router(health.router, prefix=settings.api_prefix)
    application.include_router(auth.router, prefix=settings.api_prefix)
    application.include_router(organisations.router, prefix=settings.api_prefix)
    application.include_router(companies.router, prefix=settings.api_prefix)
    application.include_router(tenders.router, prefix=settings.api_prefix)
    application.include_router(analysis.router, prefix=settings.api_prefix)
    application.include_router(intelligence.router, prefix=settings.api_prefix)
    application.include_router(notifications.router, prefix=settings.api_prefix)
    application.include_router(billing.router, prefix=settings.api_prefix)
    application.include_router(admin.router, prefix=settings.api_prefix)
    return application


app = create_app()
