"""Unit tests for fail-closed HS256 JWT verification and RBAC guards."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time

import pytest
from fastapi import HTTPException

from apps.api.middleware.auth import (
    AuthenticatedUser,
    assert_role_allowed,
    get_current_user,
    require_platform_admin,
    verify_hs256_jwt,
)
from apps.api.schemas.common import MemberRole

TEST_SECRET = "unit-test-only-signing-secret"


def _make_hs256_jwt(payload: dict, secret: str = TEST_SECRET, alg: str = "HS256") -> str:
    header = {"alg": alg, "typ": "JWT"}
    h_b64 = base64.urlsafe_b64encode(json.dumps(header).encode()).rstrip(b"=").decode()
    p_b64 = base64.urlsafe_b64encode(json.dumps(payload).encode()).rstrip(b"=").decode()
    sig = hmac.new(secret.encode(), f"{h_b64}.{p_b64}".encode(), hashlib.sha256).digest()
    s_b64 = base64.urlsafe_b64encode(sig).rstrip(b"=").decode()
    return f"{h_b64}.{p_b64}.{s_b64}"


def test_valid_jwt_succeeds() -> None:
    now = time.time()
    token = _make_hs256_jwt({"sub": "user-123", "aud": "authenticated", "exp": now + 300})
    claims = verify_hs256_jwt(token, TEST_SECRET, now_ts=now)
    assert claims["sub"] == "user-123"


def test_expired_jwt_rejected() -> None:
    now = time.time()
    token = _make_hs256_jwt({"sub": "user-123", "aud": "authenticated", "exp": now - 10})
    with pytest.raises(ValueError, match="expired"):
        verify_hs256_jwt(token, TEST_SECRET, now_ts=now)


def test_tampered_signature_rejected() -> None:
    now = time.time()
    token = _make_hs256_jwt({"sub": "user-123", "aud": "authenticated", "exp": now + 300})
    with pytest.raises(ValueError, match="signature"):
        verify_hs256_jwt(token, "wrong-secret", now_ts=now)


def test_wrong_audience_rejected() -> None:
    now = time.time()
    token = _make_hs256_jwt({"sub": "user-123", "aud": "service_role", "exp": now + 300})
    with pytest.raises(ValueError, match="audience"):
        verify_hs256_jwt(token, TEST_SECRET, expected_audience="authenticated", now_ts=now)


def test_missing_secret_fails_closed() -> None:
    token = _make_hs256_jwt({"sub": "user-123", "aud": "authenticated", "exp": time.time() + 300})
    with pytest.raises(ValueError, match="not configured"):
        verify_hs256_jwt(token, "")


def test_unsupported_alg_rejected() -> None:
    token = _make_hs256_jwt(
        {"sub": "user-123", "aud": "authenticated", "exp": time.time() + 300},
        alg="none",
    )
    with pytest.raises(ValueError, match="algorithm"):
        verify_hs256_jwt(token, TEST_SECRET)


def test_get_current_user_rejects_missing_bearer() -> None:
    with pytest.raises(HTTPException) as exc_info:
        get_current_user(authorization=None)
    assert exc_info.value.status_code == 401


def test_role_guard_and_platform_admin_guard() -> None:
    assert_role_allowed(MemberRole.ADMIN, {MemberRole.OWNER, MemberRole.ADMIN})
    with pytest.raises(HTTPException) as exc_info:
        assert_role_allowed(MemberRole.VIEWER, {MemberRole.OWNER, MemberRole.ADMIN})
    assert exc_info.value.status_code == 403

    with pytest.raises(HTTPException) as admin_exc:
        require_platform_admin(AuthenticatedUser(user_id="u1", is_platform_admin=False))
    assert admin_exc.value.status_code == 403
