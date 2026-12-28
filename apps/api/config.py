"""Runtime configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Settings:
    app_name: str = field(default_factory=lambda: os.getenv("APP_NAME", "BidSutra"))
    app_env: str = field(default_factory=lambda: os.getenv("APP_ENV", "development"))
    api_prefix: str = field(default_factory=lambda: os.getenv("API_PREFIX", "/api/v1"))
    version: str = "0.1.0"
    supabase_jwt_secret: str = field(default_factory=lambda: os.getenv("SUPABASE_JWT_SECRET", ""))
    supabase_jwt_audience: str = field(
        default_factory=lambda: os.getenv("SUPABASE_JWT_AUDIENCE", "authenticated")
    )
    database_url: str = field(default_factory=lambda: os.getenv("DATABASE_URL", ""))
    supabase_url: str = field(default_factory=lambda: os.getenv("SUPABASE_URL", ""))
    supabase_company_bucket: str = field(
        default_factory=lambda: os.getenv(
            "SUPABASE_STORAGE_COMPANY_BUCKET", "company-documents-private"
        )
    )
    cors_allowed_origins: tuple[str, ...] = field(
        default_factory=lambda: tuple(
            origin.strip()
            for origin in os.getenv("CORS_ALLOWED_ORIGINS", "http://localhost:3000").split(",")
            if origin.strip()
        )
    )
    enable_demo_data: bool = field(
        default_factory=lambda: os.getenv("ENABLE_DEMO_DATA", "true").lower() == "true"
    )
    llm_api_key: str = field(default_factory=lambda: os.getenv("LLM_API_KEY", ""))
    llm_monthly_budget_inr: float = field(
        default_factory=lambda: float(os.getenv("LLM_MONTHLY_BUDGET_INR", "2000"))
    )
    resend_api_key: str = field(default_factory=lambda: os.getenv("RESEND_API_KEY", ""))
    razorpay_key_id: str = field(default_factory=lambda: os.getenv("RAZORPAY_KEY_ID", ""))
    razorpay_webhook_secret: str = field(
        default_factory=lambda: os.getenv("RAZORPAY_WEBHOOK_SECRET", "")
    )
    cppp_connector_enabled: bool = field(
        default_factory=lambda: os.getenv("CPPP_CONNECTOR_ENABLED", "false").lower() == "true"
    )
    maharashtra_connector_enabled: bool = field(
        default_factory=lambda: os.getenv("MAHARASHTRA_CONNECTOR_ENABLED", "false").lower() == "true"
    )


def get_settings() -> Settings:
    """Return a fresh Settings snapshot from environment variables."""
    return Settings()
