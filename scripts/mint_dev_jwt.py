"""Mint a local HS256 JWT strictly for development testing (refuses APP_ENV=production)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import sys
import time


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def main() -> int:
    if os.getenv("APP_ENV", "development").lower() == "production":
        print("Refusing to mint dev JWT when APP_ENV=production.", file=sys.stderr)
        return 1
    secret = os.getenv("SUPABASE_JWT_SECRET")
    if not secret:
        print("Set SUPABASE_JWT_SECRET in your local shell first.", file=sys.stderr)
        return 1

    user_id = sys.argv[1] if len(sys.argv) > 1 else "11111111-1111-4111-8111-111111111111"
    email = sys.argv[2] if len(sys.argv) > 2 else "founder@local.test"
    now = int(time.time())
    header = _b64url(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    payload = _b64url(
        json.dumps(
            {
                "sub": user_id,
                "email": email,
                "aud": os.getenv("SUPABASE_JWT_AUDIENCE", "authenticated"),
                "role": "authenticated",
                "iat": now,
                "exp": now + 3600,
            }
        ).encode()
    )
    sig = _b64url(hmac.new(secret.encode(), f"{header}.{payload}".encode(), hashlib.sha256).digest())
    print(f"{header}.{payload}.{sig}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
