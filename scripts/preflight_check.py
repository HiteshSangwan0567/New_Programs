"""Pre-flight environment validator before deploying BidSutra to production."""

from __future__ import annotations

import os
import sys
from collections.abc import Mapping


def check_env(env: Mapping[str, str] | None = None) -> list[str]:
    """Return a list of blocking deployment errors for a target environment."""
    source = os.environ if env is None else env
    app_env = source.get("APP_ENV", "development").strip().lower()
    errors: list[str] = []

    if app_env != "production":
        errors.append("APP_ENV must be set to 'production' for production preflight.")

    db_url = source.get("DATABASE_URL", "").strip()
    if not db_url:
        errors.append("DATABASE_URL is required in production.")
    elif not db_url.startswith(("postgresql://", "postgres://")):
        errors.append("DATABASE_URL must be a postgresql:// or postgres:// URI.")

    jwt_secret = source.get("SUPABASE_JWT_SECRET", "").strip()
    if not jwt_secret:
        errors.append("SUPABASE_JWT_SECRET is required for JWT verification.")
    elif len(jwt_secret) < 32:
        errors.append("SUPABASE_JWT_SECRET must be at least 32 characters.")

    if source.get("ENABLE_DEMO_DATA", "false").strip().lower() == "true":
        errors.append("ENABLE_DEMO_DATA must be 'false' in production.")

    cors = source.get("CORS_ORIGINS", "").strip()
    if not cors or "*" in cors:
        errors.append("CORS_ORIGINS must list explicit origin(s) and must not contain '*'.")

    # Optional provider warnings are tracked separately so core API can deploy safely.
    for flag in ("CPPP_CONNECTOR_ENABLED", "MAHARASHTRA_CONNECTOR_ENABLED"):
        if (
            source.get(flag, "false").strip().lower() == "true"
            and source.get("PORTAL_TERMS_REVIEWED", "false").strip().lower() != "true"
        ):
            errors.append(
                f"{flag}=true requires PORTAL_TERMS_REVIEWED=true after docs/04_DATA_SOURCE_REGISTER.md sign-off."
            )

    return errors


def check_optional_providers(env: Mapping[str, str] | None = None) -> list[str]:
    """Return non-blocking warnings for optional integrations not yet configured."""
    source = os.environ if env is None else env
    warnings: list[str] = []
    if not source.get("SUPABASE_URL", "").strip():
        warnings.append("SUPABASE_URL not set: private document signed-URL routes will return 501.")
    if not source.get("LLM_API_KEY", "").strip():
        warnings.append("LLM_API_KEY not set: live AI extraction endpoint will return 501.")
    if not source.get("RESEND_API_KEY", "").strip():
        warnings.append("RESEND_API_KEY not set: outbound email digest delivery disabled.")
    if not (source.get("RAZORPAY_KEY_ID", "").strip() and source.get("RAZORPAY_WEBHOOK_SECRET", "").strip()):
        warnings.append("RAZORPAY_KEY_ID/RAZORPAY_WEBHOOK_SECRET not set: live checkout/webhooks disabled.")
    return warnings


def main() -> int:
    errors = check_env()
    warnings = check_optional_providers()
    for w in warnings:
        print(f"WARN: {w}")
    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1
    print("OK: BidSutra production preflight checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
