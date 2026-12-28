"""Billing checkout (server-side pricing) and HMAC-verified idempotent Razorpay webhooks."""

from __future__ import annotations

import hashlib
import hmac
import json
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict

from apps.api.config import get_settings
from apps.api.middleware.auth import TenantContext, assert_role_allowed, get_tenant_context
from apps.api.schemas.common import MemberRole
from apps.api.services.postgres_store import get_postgres_repo
from apps.api.services.store import _now_iso, get_store

router = APIRouter(tags=["billing"])


class CheckoutRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    plan_code: Literal["starter", "professional", "team"]
    billing_cycle: Literal["monthly", "annual"] = "annual"


def verify_razorpay_signature(raw_body: bytes, signature: str, secret: str) -> bool:
    """Constant-time HMAC-SHA256 verification of X-Razorpay-Signature."""
    if not secret or not signature:
        return False
    expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


@router.post("/billing/checkout")
def create_billing_checkout(
    body: CheckoutRequest,
    ctx: Annotated[TenantContext, Depends(get_tenant_context)],
) -> dict:
    assert_role_allowed(ctx.member_role, {MemberRole.OWNER, MemberRole.ADMIN})
    settings = get_settings()
    pg = get_postgres_repo(settings.database_url)
    if pg is not None:
        plan = next((p for p in pg.list_plans() if p["code"] == body.plan_code), None)
    else:
        plan = get_store().plans.get(body.plan_code)
    if not plan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Plan not found.")

    # Never trust client-supplied prices; calculate strictly server-side from catalog.
    amount_inr = plan["annual_price"] if body.billing_cycle == "annual" else plan["monthly_price"]
    if not settings.razorpay_key_id:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail={
                "code": "RAZORPAY_NOT_CONFIGURED",
                "message": "Set RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET to create live checkouts.",
                "server_quoted_amount_inr": amount_inr,
                "gst_excluded": True,
                "plan_code": body.plan_code,
                "billing_cycle": body.billing_cycle,
            },
        )
    return {
        "plan_code": body.plan_code,
        "billing_cycle": body.billing_cycle,
        "amount_paise": int(amount_inr * 100),
        "currency": "INR",
        "gst_excluded": True,
        "organisation_id": ctx.organisation_id,
    }


@router.post("/webhooks/razorpay")
async def handle_razorpay_webhook(
    request: Request,
    x_razorpay_signature: str | None = Header(default=None),
    x_razorpay_event_id: str | None = Header(default=None),
) -> dict:
    settings = get_settings()
    if not settings.razorpay_webhook_secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Webhook signing secret is not configured.",
        )

    raw_body = await request.body()
    if not verify_razorpay_signature(
        raw_body, x_razorpay_signature or "", settings.razorpay_webhook_secret
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Razorpay webhook signature.",
        )

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Malformed webhook JSON."
        ) from exc

    event_id = x_razorpay_event_id or payload.get("id")
    if not event_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing provider event identifier.",
        )

    pg = get_postgres_repo(settings.database_url)
    event_type = str(payload.get("event", "unknown"))
    if pg is not None:
        outcome = pg.process_razorpay_webhook(
            event_id=event_id,
            event_type=event_type,
            payload=payload,
        )
        if outcome == "duplicate_ignored":
            return {"status": "duplicate_ignored", "event_id": event_id}
        return {"status": "processed", "event_id": event_id, "event_type": event_type}

    store = get_store()
    with store.lock:
        if event_id in store.billing_webhook_events:
            return {"status": "duplicate_ignored", "event_id": event_id}

        sub_entity = payload.get("payload", {}).get("subscription", {}).get("entity", {})
        notes = sub_entity.get("notes", {}) if isinstance(sub_entity, dict) else {}
        org_id = notes.get("organisation_id")
        plan_code = notes.get("plan_code")

        record = {
            "provider": "razorpay",
            "provider_event_id": event_id,
            "event_type": event_type,
            "signature_verified": True,
            "processed_at": _now_iso(),
        }
        store.billing_webhook_events[event_id] = record

        if org_id and org_id in store.organisations:
            current_sub = store.subscriptions.get(org_id, {"organisation_id": org_id})
            if event_type in {"subscription.activated", "subscription.charged"}:
                if plan_code in store.plans:
                    current_sub["plan_code"] = plan_code
                current_sub["status"] = "active"
                current_sub["razorpay_subscription_id"] = sub_entity.get("id")
                store.subscriptions[org_id] = current_sub
            elif event_type == "subscription.cancelled":
                current_sub["status"] = "cancelled"
                current_sub["cancelled_at"] = _now_iso()
                store.subscriptions[org_id] = current_sub

            store.log_audit(
                organisation_id=org_id,
                actor_user_id=None,
                action=f"billing.webhook.{event_type}",
                resource_type="subscription",
                metadata={"event_id": event_id},
            )

    return {"status": "processed", "event_id": event_id, "event_type": event_type}
