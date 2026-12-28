"""AI tender extraction trigger and retrieval routes (Milestone 4 / Postgres-wired)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from apps.api.config import get_settings
from apps.api.middleware.auth import TenantContext, assert_role_allowed, get_tenant_context
from apps.api.schemas.common import MemberRole
from apps.api.services.postgres_store import get_postgres_repo
from apps.api.services.store import DEMO_TENDER_IT_ID, _now_iso, get_store

router = APIRouter(prefix="/tenders", tags=["extraction"])

DEMO_SAMPLE_PATH = (
    Path(__file__).resolve().parents[3] / "ai" / "extraction" / "sample_extraction_demo.json"
)


@router.post("/{tender_id}/analyse", status_code=202)
def analyse_tender(
    tender_id: str,
    ctx: Annotated[TenantContext, Depends(get_tenant_context)],
) -> dict:
    assert_role_allowed(ctx.member_role, {MemberRole.OWNER, MemberRole.ADMIN, MemberRole.MEMBER})
    settings = get_settings()
    pg = get_postgres_repo(settings.database_url)
    if pg is not None:
        if not pg.get_tender_detail(tender_id, include_requirements=False):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tender not found.")
        plan = pg.get_plan_for_org(ctx.organisation_id)
        monthly_quota = int(plan["entitlements"].get("ai_analyses_per_month", 0))
        used = pg.get_ai_usage_this_month(ctx.organisation_id)
        if used >= monthly_quota:
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail=f"Monthly AI analysis quota ({monthly_quota}) reached for plan '{plan['code']}'.",
            )
        existing = pg.get_latest_extraction(tender_id)
        if existing:
            return {"status": "cached", "tender_id": tender_id, "extraction": existing}
        if not settings.llm_api_key:
            raise HTTPException(
                status_code=status.HTTP_501_NOT_IMPLEMENTED,
                detail="LLM extraction provider is not configured (set LLM_API_KEY).",
            )
        pg.record_ai_usage(ctx.organisation_id, tender_id)
        return {"status": "queued", "tender_id": tender_id, "message": "Extraction job queued."}

    store = get_store()
    if tender_id not in store.tenders:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tender not found.")

    plan = store.get_plan_for_org(ctx.organisation_id)
    monthly_quota = int(plan["entitlements"].get("ai_analyses_per_month", 0))
    used_this_month = sum(
        u["quantity"]
        for u in store.usage_events
        if u["organisation_id"] == ctx.organisation_id and u["event_type"] == "ai_analysis"
    )
    if used_this_month >= monthly_quota:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=f"Monthly AI analysis quota ({monthly_quota}) reached for plan '{plan['code']}'.",
        )

    existing = store.extractions.get(tender_id)
    if existing:
        return {"status": "cached", "tender_id": tender_id, "extraction": existing}

    if not settings.llm_api_key:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail=(
                "LLM extraction provider is not configured (set LLM_API_KEY). "
                "Refusing to fabricate an AI analysis."
            ),
        )

    store.usage_events.append(
        {
            "id": store.new_id(),
            "organisation_id": ctx.organisation_id,
            "event_type": "ai_analysis",
            "quantity": 1,
            "reference_id": tender_id,
            "occurred_at": _now_iso(),
        }
    )
    return {
        "status": "queued",
        "tender_id": tender_id,
        "message": "Extraction job queued for worker execution.",
    }


@router.get("/{tender_id}/extraction")
def get_tender_extraction(
    tender_id: str,
    ctx: Annotated[TenantContext, Depends(get_tenant_context)],
) -> dict:
    _ = ctx
    settings = get_settings()
    pg = get_postgres_repo(settings.database_url)
    if pg is not None:
        if not pg.get_tender_detail(tender_id, include_requirements=False):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tender not found.")
        payload = pg.get_latest_extraction(tender_id)
        if payload is not None:
            return payload
        if tender_id == DEMO_TENDER_IT_ID and settings.enable_demo_data and DEMO_SAMPLE_PATH.is_file():
            return json.loads(DEMO_SAMPLE_PATH.read_text(encoding="utf-8"))
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No extraction available yet.")

    store = get_store()
    if tender_id not in store.tenders:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tender not found.")

    if tender_id in store.extractions:
        return store.extractions[tender_id]

    if tender_id == DEMO_TENDER_IT_ID and settings.enable_demo_data and DEMO_SAMPLE_PATH.is_file():
        return json.loads(DEMO_SAMPLE_PATH.read_text(encoding="utf-8"))

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="No extraction available yet for this tender.",
    )
