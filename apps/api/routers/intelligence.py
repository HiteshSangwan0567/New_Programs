"""Eligibility matching, saved tenders, bid-readiness checklists, calendar, and billing plans."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from apps.api.config import get_settings
from apps.api.middleware.auth import TenantContext, assert_role_allowed, get_tenant_context
from apps.api.schemas.api import (
    ChecklistItemUpdateRequest,
    EvidenceOverrideRequest,
    MatchRunRequest,
    SavedTenderUpdateRequest,
    SaveTenderRequest,
)
from apps.api.schemas.common import MemberRole
from apps.api.services.eligibility_engine import assess_tender
from apps.api.services.postgres_store import get_postgres_repo
from apps.api.services.store import _now_iso, get_store

router = APIRouter(tags=["intelligence"])

WRITE_ROLES = {MemberRole.OWNER, MemberRole.ADMIN, MemberRole.MEMBER}


@router.post("/companies/{company_id}/match")
def run_company_match(
    company_id: str,
    body: MatchRunRequest,
    ctx: Annotated[TenantContext, Depends(get_tenant_context)],
) -> dict:
    assert_role_allowed(ctx.member_role, WRITE_ROLES)
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        company_snap = pg.build_company_snapshot(company_id, ctx.organisation_id)
        if not company_snap:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company profile not found.")
        tender_ids = (
            [body.tender_id]
            if body.tender_id
            else [t["id"] for t in pg.search_tenders(page_size=50)["items"]]
        )
        pg_created: list[dict] = []
        for tid in tender_ids:
            tender_snap = pg.build_tender_snapshot(tid)
            if not tender_snap:
                if body.tender_id:
                    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tender not found.")
                continue
            result = assess_tender(company_snap, tender_snap)
            dumped = result.model_dump(mode="json")
            aid = pg.save_assessment(
                organisation_id=ctx.organisation_id,
                company_id=company_id,
                tender_id=tid,
                result=dumped,
            )
            pg_created.append({"id": aid, "tender_title": tender_snap.title, **dumped})
        pg_created.sort(key=lambda r: r["weighted_score"], reverse=True)
        return {"items": pg_created, "total": len(pg_created)}

    store = get_store()
    company_snap = store.build_company_snapshot(company_id, ctx.organisation_id)
    if not company_snap:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company profile not found.")

    tender_ids = [body.tender_id] if body.tender_id else list(store.tenders.keys())
    created: list[dict] = []

    for tid in tender_ids:
        tender_snap = store.build_tender_snapshot(tid)
        if not tender_snap:
            if body.tender_id:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tender not found.")
            continue
        result = assess_tender(company_snap, tender_snap)
        aid = store.new_id()
        record = {
            "id": aid,
            "organisation_id": ctx.organisation_id,
            "tender_title": tender_snap.title,
            "is_demo": bool(store.tenders[tid].get("is_demo")),
            "assessed_at": _now_iso(),
            "overrides": {},
            **result.model_dump(mode="json"),
        }
        store.assessments[aid] = record
        created.append(record)

    created.sort(key=lambda r: r["weighted_score"], reverse=True)
    return {"items": created, "total": len(created)}


@router.get("/companies/{company_id}/matches")
def list_company_matches(
    company_id: str,
    ctx: Annotated[TenantContext, Depends(get_tenant_context)],
    decision: str | None = None,
    min_score: float | None = Query(default=None, ge=0, le=100),
) -> dict:
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        if not pg.get_company(company_id, ctx.organisation_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company profile not found.")
        items = pg.list_company_matches(
            organisation_id=ctx.organisation_id,
            company_id=company_id,
            decision=decision,
            min_score=min_score,
        )
        return {"items": items, "total": len(items)}

    store = get_store()
    if not store.build_company_snapshot(company_id, ctx.organisation_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company profile not found.")
    latest_by_tender: dict[str, dict] = {}
    for row in store.assessments.values():
        if row["organisation_id"] != ctx.organisation_id or row["company_id"] != company_id:
            continue
        latest_by_tender[row["tender_id"]] = row

    items = list(latest_by_tender.values())
    if decision:
        items = [r for r in items if r["decision"] == decision]
    if min_score is not None:
        items = [r for r in items if r["weighted_score"] >= min_score]
    items.sort(key=lambda r: r["weighted_score"], reverse=True)
    return {"items": items, "total": len(items)}


@router.get("/assessments/{assessment_id}")
def get_assessment(
    assessment_id: str,
    ctx: Annotated[TenantContext, Depends(get_tenant_context)],
) -> dict:
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        row = pg.get_assessment_detail(assessment_id, ctx.organisation_id)
        if not row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found.")
        return row

    store = get_store()
    row = store.assessments.get(assessment_id)
    if not row or row["organisation_id"] != ctx.organisation_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found.")
    return row


@router.patch("/assessments/{assessment_id}/evidence/{requirement_id}/override")
def override_assessment_evidence(
    assessment_id: str,
    requirement_id: str,
    body: EvidenceOverrideRequest,
    ctx: Annotated[TenantContext, Depends(get_tenant_context)],
) -> dict:
    assert_role_allowed(ctx.member_role, WRITE_ROLES)
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        existing = pg.get_assessment_detail(assessment_id, ctx.organisation_id)
        if not existing:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found.")
        override_entry = pg.override_evidence(
            assessment_id=assessment_id,
            requirement_id=requirement_id,
            organisation_id=ctx.organisation_id,
            actor_user_id=ctx.user.user_id,
            override_status=str(body.override_status),
            note=body.note,
        )
        if not override_entry:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Requirement not found in assessment.",
            )
        return {"assessment_id": assessment_id, "override": override_entry}

    store = get_store()
    row = store.assessments.get(assessment_id)
    if not row or row["organisation_id"] != ctx.organisation_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found.")
    if not any(r["requirement_id"] == requirement_id for r in row["results"]):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Requirement not found in assessment.")

    # Preserve original engine output; store human override alongside it and audit log.
    override_entry = {
        "requirement_id": requirement_id,
        "override_status": str(body.override_status),
        "note": body.note,
        "overridden_by": ctx.user.user_id,
        "overridden_at": _now_iso(),
    }
    row["overrides"][requirement_id] = override_entry
    store.log_audit(
        organisation_id=ctx.organisation_id,
        actor_user_id=ctx.user.user_id,
        action="eligibility.evidence_overridden",
        resource_type="eligibility_assessment",
        resource_id=assessment_id,
        metadata=override_entry,
    )
    return {"assessment_id": assessment_id, "override": override_entry}


@router.post("/tenders/{tender_id}/save", status_code=201)
def save_tender(
    tender_id: str,
    body: SaveTenderRequest,
    ctx: Annotated[TenantContext, Depends(get_tenant_context)],
) -> dict:
    assert_role_allowed(ctx.member_role, WRITE_ROLES)
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        if not pg.get_tender_detail(tender_id, include_requirements=False):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tender not found.")
        return pg.save_tender_with_checklist(
            organisation_id=ctx.organisation_id,
            tender_id=tender_id,
            company_id=body.company_id,
            saved_by=ctx.user.user_id,
        )

    store = get_store()
    tender = store.tenders.get(tender_id)
    if not tender:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tender not found.")

    with store.lock:
        existing = next(
            (
                s
                for s in store.saved_tenders.values()
                if s["organisation_id"] == ctx.organisation_id and s["tender_id"] == tender_id
            ),
            None,
        )
        if existing:
            return existing

        plan = store.get_plan_for_org(ctx.organisation_id)
        limit = int(plan["entitlements"].get("saved_tenders", 5))
        current_count = sum(
            1 for s in store.saved_tenders.values() if s["organisation_id"] == ctx.organisation_id
        )
        if current_count >= limit:
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail=f"Plan saved tender limit ({limit}) reached.",
            )

        sid = store.new_id()
        record = {
            "id": sid,
            "organisation_id": ctx.organisation_id,
            "company_id": body.company_id,
            "tender_id": tender_id,
            "tender_title": tender["title"],
            "submission_deadline_at": tender.get("submission_deadline_at"),
            "stage": "evaluating",
            "assigned_to": ctx.user.user_id,
            "notes": body.notes,
            "created_at": _now_iso(),
        }
        store.saved_tenders[sid] = record
        # Auto-generate bid-readiness checklist items from extracted requirements.
        store.checklist_items[sid] = [
            {
                "id": store.new_id(),
                "saved_tender_id": sid,
                "organisation_id": ctx.organisation_id,
                "requirement_id": req["id"],
                "title": req["title"],
                "category": req["taxonomy_code"].split(".", 1)[0],
                "is_mandatory": req.get("is_mandatory", True),
                "clause_ref": req.get("clause_ref"),
                "evidence_page": req.get("evidence_page"),
                "status": "pending",
                "linked_document_id": None,
                "assigned_to": None,
                "due_at": tender.get("submission_deadline_at"),
            }
            for req in store.tender_requirements.get(tender_id, [])
        ]
    return record


@router.get("/saved-tenders")
def list_saved_tenders(
    ctx: Annotated[TenantContext, Depends(get_tenant_context)],
    stage: str | None = None,
) -> dict:
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        items = pg.list_saved_tenders(ctx.organisation_id, stage=stage)
        return {"items": items, "total": len(items)}
    store = get_store()
    items = [s for s in store.saved_tenders.values() if s["organisation_id"] == ctx.organisation_id]
    if stage:
        items = [s for s in items if s["stage"] == stage]
    return {"items": items, "total": len(items)}


@router.patch("/saved-tenders/{saved_id}")
def update_saved_tender(
    saved_id: str,
    body: SavedTenderUpdateRequest,
    ctx: Annotated[TenantContext, Depends(get_tenant_context)],
) -> dict:
    assert_role_allowed(ctx.member_role, WRITE_ROLES)
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        updated = pg.update_saved_tender(
            saved_id=saved_id,
            organisation_id=ctx.organisation_id,
            updates=body.model_dump(exclude_unset=True),
        )
        if not updated:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Saved tender not found.")
        return updated
    store = get_store()
    row = store.saved_tenders.get(saved_id)
    if not row or row["organisation_id"] != ctx.organisation_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Saved tender not found.")
    row.update(body.model_dump(exclude_unset=True))
    return row


@router.get("/saved-tenders/{saved_id}/checklist")
def get_saved_checklist(
    saved_id: str,
    ctx: Annotated[TenantContext, Depends(get_tenant_context)],
) -> dict:
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        items = pg.get_saved_checklist(saved_id, ctx.organisation_id)
        if items is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Saved tender not found.")
        return {"saved_tender_id": saved_id, "items": items, "total": len(items)}
    store = get_store()
    row = store.saved_tenders.get(saved_id)
    if not row or row["organisation_id"] != ctx.organisation_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Saved tender not found.")
    items = store.checklist_items.get(saved_id, [])
    return {"saved_tender_id": saved_id, "items": items, "total": len(items)}


@router.patch("/saved-tenders/{saved_id}/checklist/{item_id}")
def update_checklist_item(
    saved_id: str,
    item_id: str,
    body: ChecklistItemUpdateRequest,
    ctx: Annotated[TenantContext, Depends(get_tenant_context)],
) -> dict:
    assert_role_allowed(ctx.member_role, WRITE_ROLES)
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        updated = pg.update_checklist_item(
            saved_id=saved_id,
            item_id=item_id,
            organisation_id=ctx.organisation_id,
            updates=body.model_dump(exclude_unset=True, mode="json"),
        )
        if not updated:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Checklist item not found.")
        return updated
    store = get_store()
    row = store.saved_tenders.get(saved_id)
    if not row or row["organisation_id"] != ctx.organisation_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Saved tender not found.")
    item = next((i for i in store.checklist_items.get(saved_id, []) if i["id"] == item_id), None)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Checklist item not found.")
    item.update(body.model_dump(exclude_unset=True, mode="json"))
    return item


@router.get("/calendar")
def get_calendar_events(ctx: Annotated[TenantContext, Depends(get_tenant_context)]) -> dict:
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        entries = pg.get_calendar_events(ctx.organisation_id)
        return {"items": entries, "total": len(entries)}
    store = get_store()
    entries = []
    for s in store.saved_tenders.values():
        if s["organisation_id"] != ctx.organisation_id:
            continue
        t = store.tenders.get(s["tender_id"])
        if not t:
            continue
        if t.get("pre_bid_at"):
            entries.append({"type": "pre_bid", "tender_id": t["id"], "title": t["title"], "at": t["pre_bid_at"]})
        if t.get("submission_deadline_at"):
            entries.append(
                {
                    "type": "submission_deadline",
                    "tender_id": t["id"],
                    "title": t["title"],
                    "at": t["submission_deadline_at"],
                }
            )
    for cert in store.certifications.values():
        if cert["organisation_id"] == ctx.organisation_id and cert.get("expiry_date"):
            entries.append(
                {
                    "type": "certification_expiry",
                    "company_id": cert["company_id"],
                    "title": f"{cert['cert_type']} certificate expiry",
                    "at": cert["expiry_date"],
                }
            )
    entries.sort(key=lambda e: e["at"])
    return {"items": entries, "total": len(entries)}


@router.get("/billing/plans")
def list_billing_plans() -> dict:
    pg = get_postgres_repo(get_settings().database_url)
    items = pg.list_plans() if pg is not None else list(get_store().plans.values())
    return {
        "currency": "INR",
        "gst_note": "Prices exclude applicable GST.",
        "founding_offer": {
            "name": "BidSutra Founding Member",
            "annual_price_inr": 9999,
            "seat_cap": 20,
            "note": "Available only once covered features & verified sources are live.",
        },
        "items": items,
    }


@router.get("/billing/subscription")
def get_org_subscription(ctx: Annotated[TenantContext, Depends(get_tenant_context)]) -> dict:
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        detail = pg.get_org_subscription_detail(ctx.organisation_id)
        return {**detail, "plan": pg.get_plan_for_org(ctx.organisation_id)}
    store = get_store()
    sub = store.subscriptions.get(ctx.organisation_id)
    plan = store.get_plan_for_org(ctx.organisation_id)
    usage = {
        "company_profiles": sum(
            1 for c in store.companies.values() if c["organisation_id"] == ctx.organisation_id
        ),
        "seats": sum(1 for (oid, _) in store.memberships if oid == ctx.organisation_id),
        "saved_tenders": sum(
            1 for s in store.saved_tenders.values() if s["organisation_id"] == ctx.organisation_id
        ),
    }
    return {"subscription": sub, "plan": plan, "usage": usage}
