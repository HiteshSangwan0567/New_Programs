"""Fail-closed Supabase HS256 JWT verification & organisation RBAC guards.

Milestone 2 will add JWKS/RS256/ES256 support if Supabase project keys use asymmetric signing,
plus live database lookup against `organisation_members`.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, HTTPException, status

from apps.api.config import get_settings
from apps.api.schemas.common import MemberRole
from apps.api.services.postgres_store import get_postgres_repo
from apps.api.services.store import get_store


@dataclass(frozen=True)
class AuthenticatedUser:
    user_id: str
    email: str | None = None
    role: str = "authenticated"
    is_platform_admin: bool = False


@dataclass(frozen=True)
class TenantContext:
    user: AuthenticatedUser
    organisation_id: str
    member_role: MemberRole


def _b64url_decode(segment: str) -> bytes:
    padding = "=" * ((4 - len(segment) % 4) % 4)
    return base64.urlsafe_b64decode(segment + padding)


def verify_hs256_jwt(
    token: str,
    secret: str,
    *,
    expected_audience: str | None = "authenticated",
    now_ts: float | None = None,
) -> dict:
    """Verify an HS256 JWT using constant-time HMAC comparison and check exp/aud/sub."""
    if not secret:
        raise ValueError("JWT secret is not configured")

    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("Malformed JWT structure")

    header_b64, payload_b64, signature_b64 = parts
    try:
        header = json.loads(_b64url_decode(header_b64))
        payload = json.loads(_b64url_decode(payload_b64))
        provided_sig = _b64url_decode(signature_b64)
    except Exception as exc:
        raise ValueError("Invalid JWT encoding") from exc

    if header.get("alg") != "HS256":
        raise ValueError("Unsupported JWT algorithm")

    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    expected_sig = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    if not hmac.compare_digest(provided_sig, expected_sig):
        raise ValueError("Invalid JWT signature")

    current = time.time() if now_ts is None else now_ts
    exp = payload.get("exp")
    if not isinstance(exp, (int, float)) or exp <= current:
        raise ValueError("JWT expired or missing exp")

    nbf = payload.get("nbf")
    if isinstance(nbf, (int, float)) and nbf > current:
        raise ValueError("JWT not yet valid")

    if expected_audience:
        aud = payload.get("aud")
        aud_list = [aud] if isinstance(aud, str) else (aud if isinstance(aud, list) else [])
        if expected_audience not in aud_list:
            raise ValueError("Invalid JWT audience")

    sub = payload.get("sub")
    if not isinstance(sub, str) or not sub.strip():
        raise ValueError("JWT missing sub claim")

    return payload


def _user_from_claims(claims: dict) -> AuthenticatedUser:
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        db_user = pg.get_user(claims["sub"])
    else:
        db_user = get_store().users.get(claims["sub"])
    # Platform admin comes strictly from persisted user record, NEVER JWT claim.
    return AuthenticatedUser(
        user_id=claims["sub"],
        email=claims.get("email"),
        role=claims.get("role", "authenticated"),
        is_platform_admin=bool(db_user and db_user.get("is_platform_admin")),
    )


def get_current_user(authorization: str | None = Header(default=None)) -> AuthenticatedUser:
    """FastAPI dependency enforcing Bearer token verification (fails closed)."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Authorization Bearer header.",
        )

    token = authorization.removeprefix("Bearer ").strip()
    settings = get_settings()
    try:
        claims = verify_hs256_jwt(
            token,
            settings.supabase_jwt_secret,
            expected_audience=settings.supabase_jwt_audience,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Authentication failed: {exc}",
        ) from exc

    return _user_from_claims(claims)


def get_optional_user(
    authorization: str | None = Header(default=None),
) -> AuthenticatedUser | None:
    """Allow anonymous read access on public discovery routes; reject malformed headers."""
    if not authorization:
        return None
    return get_current_user(authorization=authorization)


def get_tenant_context(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    x_organisation_id: str | None = Header(default=None),
) -> TenantContext:
    """Resolve active organisation and verify caller membership (prevents cross-tenant access)."""
    pg = get_postgres_repo(get_settings().database_url)
    memberships = (
        pg.get_user_memberships(user.user_id)
        if pg is not None
        else get_store().get_user_memberships(user.user_id)
    )
    if not memberships:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No organisation membership found. Call POST /api/v1/auth/profile first.",
        )

    if x_organisation_id:
        match = next(
            (m for m in memberships if m["organisation_id"] == x_organisation_id),
            None,
        )
        if not match:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Caller is not a member of the requested organisation.",
            )
        chosen = match
    else:
        chosen = memberships[0]

    return TenantContext(
        user=user,
        organisation_id=chosen["organisation_id"],
        member_role=MemberRole(chosen["role"]),
    )


def assert_role_allowed(member_role: MemberRole, allowed_roles: set[MemberRole]) -> None:
    """Guard enforcing organisation RBAC boundaries."""
    if member_role not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient organisation role for this action.",
        )


def require_platform_admin(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> AuthenticatedUser:
    """Guard restricting /admin endpoints to verified platform admins."""
    if not user.is_platform_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Platform administrator privileges required.",
        )
    return user
