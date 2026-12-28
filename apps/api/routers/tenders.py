"""Tender discovery, detail, documents, events, and saved-search routes."""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from apps.api.config import get_settings
from apps.api.middleware.auth import (
    AuthenticatedUser,
    TenantContext,
    assert_role_allowed,
    get_current_user,
    get_optional_user,
    get_tenant_context,
)
from apps.api.schemas.api import SavedSearchCreateRequest, TenderSummary
from apps.api.schemas.common import MemberRole
from apps.api.services.postgres_store import get_postgres_repo
from apps.api.services.store import _now_iso, get_store

router = APIRouter(tags=["tenders"])


def _matches_query(tender: dict, q: str | None, exclude: str | None) -> bool:
    haystack = " ".join(
        str(tender.get(k) or "") for k in ("title", "reference_no", "buyer_name", "description", "sector")
    ).lower()

    if q:
        phrases = re.findall(r'"([^"]+)"', q)
        remainder = re.sub(r'"[^"]+"', " ", q)
        tokens = remainder.split()
        for phrase in phrases:
            if phrase.lower() not in haystack:
                return False
        for token in tokens:
            if token.startswith("-") and len(token) > 1:
                if token[1:].lower() in haystack:
                    return False
            elif token.lower() not in haystack:
                return False

    if exclude:
        for term in re.split(r"[,\s]+", exclude.strip()):
            if term and term.lower() in haystack:
                return False
    return True


def _to_summary(row: dict, amendment_count: int) -> dict:
    return TenderSummary(
        id=row["id"],
        title=row["title"],
        reference_no=row.get("reference_no"),
        buyer_name=row["buyer_name"],
        source_code=row["source_code"],
        official_url=row["official_url"],
        sector=row["sector"],
        procurement_type=row["procurement_type"],
        country_code=row["country_code"],
        region_code=row["region_code"],
        currency_code=row["currency_code"],
        estimated_value=row.get("estimated_value"),
        emd_amount=row.get("emd_amount"),
        tender_fee=row.get("tender_fee"),
        published_at=row.get("published_at"),
        pre_bid_at=row.get("pre_bid_at"),
        submission_deadline_at=row.get("submission_deadline_at"),
        status=row["status"],
        quality_score=row["quality_score"],
        verification_status=row["verification_status"],
        last_verified_at=row.get("last_verified_at"),
        is_demo=row.get("is_demo", False),
        amendment_count=amendment_count,
    ).model_dump()


@router.get("/tenders")
def search_tenders(
    q: str | None = None,
    exclude: str | None = None,
    state: str | None = None,
    sector: str | None = None,
    procurement_type: str | None = None,
    source_code: str | None = None,
    ref_no: str | None = None,
    min_value: Annotated[float | None, Query(ge=0)] = None,
    max_value: Annotated[float | None, Query(ge=0)] = None,
    deadline_days: Annotated[int | None, Query(ge=1, le=365)] = None,
    tender_status: Annotated[str | None, Query(alias="status")] = None,
    include_demo: bool = True,
    sort: str = "deadline_asc",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    user: Annotated[AuthenticatedUser | None, Depends(get_optional_user)] = None,
) -> dict:
    """Public/authenticated discovery with phrase/exclusion search and facet filters."""
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        pg_res = pg.search_tenders(
            q=q,
            exclude=exclude,
            sector=sector,
            region_code=state,
            procurement_type=procurement_type,
            source_code=source_code,
            ref_no=ref_no,
            min_value=min_value,
            max_value=max_value,
            tender_status=tender_status,
            include_demo=include_demo,
            deadline_days=deadline_days,
            sort=sort,
            page=page,
            page_size=page_size,
        )
        return {
            **pg_res,
            "authenticated": user is not None,
            "coverage_disclosure": (
                "v1 scope: Maharashtra eTender & CPPP (live PostgreSQL FTS; demo records clearly labelled)."
            ),
            "disclaimer": "Official portal documents prevail. Verify eligibility and deadlines directly at the source URL.",
        }

    store = get_store()
    now = datetime.now(UTC)
    results: list[dict] = []

    for row in store.tenders.values():
        if row["status"] == "draft":
            continue
        if not include_demo and row.get("is_demo"):
            continue
        if state and (row.get("region_code") or "").lower() != state.lower():
            continue
        if sector and (row.get("sector") or "").lower() != sector.lower():
            continue
        if procurement_type and (row.get("procurement_type") or "").lower() != procurement_type.lower():
            continue
        if source_code and (row.get("source_code") or "").lower() != source_code.lower():
            continue
        if ref_no and ref_no.lower() not in (row.get("reference_no") or "").lower():
            continue
        if tender_status and row.get("status", "").lower() != tender_status.lower():
            continue
        est = row.get("estimated_value")
        if min_value is not None and (est is None or est < min_value):
            continue
        if max_value is not None and (est is None or est > max_value):
            continue
        if deadline_days is not None:
            dl = row.get("submission_deadline_at")
            if not dl:
                continue
            dl_dt = datetime.fromisoformat(dl)
            if not (now <= dl_dt <= now + timedelta(days=deadline_days)):
                continue
        if not _matches_query(row, q, exclude):
            continue
        events = store.tender_events.get(row["id"], [])
        results.append(_to_summary(row, len(events)))

    if sort == "value_desc":
        results.sort(key=lambda r: r.get("estimated_value") or -1, reverse=True)
    elif sort == "published_desc":
        results.sort(key=lambda r: r.get("published_at") or "", reverse=True)
    else:
        results.sort(key=lambda r: r.get("submission_deadline_at") or "9999-12-31")

    total = len(results)
    start = (page - 1) * page_size
    page_items = results[start : start + page_size]

    return {
        "items": page_items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "authenticated": user is not None,
        "coverage_disclosure": (
            "v1 scope: Maharashtra eTender & CPPP (demo records clearly labelled until permitted ingestion is enabled)."
        ),
        "disclaimer": "Official portal documents prevail. Verify eligibility and deadlines directly at the source URL.",
    }


@router.get("/tenders/{tender_id}")
def get_tender_detail(
    tender_id: str,
    user: Annotated[AuthenticatedUser | None, Depends(get_optional_user)] = None,
) -> dict:
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        detail = pg.get_tender_detail(tender_id, include_requirements=user is not None)
        if not detail:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tender not found.")
        return detail

    store = get_store()
    row = store.tenders.get(tender_id)
    if not row or row["status"] == "draft":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tender not found.")
    events = store.tender_events.get(tender_id, [])
    payload = {
        **_to_summary(row, len(events)),
        "description": row.get("description"),
        "requirements_gated": user is None,
        "requirements_count": len(store.tender_requirements.get(tender_id, [])),
        "requirements": store.tender_requirements.get(tender_id, []) if user else [],
        "events": events if user else [],
        "disclaimer": (
            "BidSutra is an independent private information service. Official tender documents "
            "prevail over extracted summaries."
        ),
    }
    return payload


@router.get("/tenders/{tender_id}/documents")
def get_tender_documents(
    tender_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> dict:
    _ = user
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        res = pg.get_tender_documents(tender_id)
        if not res:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tender not found.")
        return res
    store = get_store()
    tender = store.tenders.get(tender_id)
    if not tender:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tender not found.")
    docs = store.tender_documents.get(tender_id, [])
    return {
        "tender_id": tender_id,
        "official_url": tender["official_url"],
        "items": docs,
        "total": len(docs),
    }


@router.get("/tenders/{tender_id}/events")
def get_tender_events(
    tender_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> dict:
    _ = user
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        res = pg.get_tender_events(tender_id)
        if not res:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tender not found.")
        return res
    store = get_store()
    if tender_id not in store.tenders:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tender not found.")
    events = store.tender_events.get(tender_id, [])
    return {"tender_id": tender_id, "items": events, "total": len(events)}


@router.post("/saved-searches", status_code=201)
def create_saved_search(
    body: SavedSearchCreateRequest,
    ctx: Annotated[TenantContext, Depends(get_tenant_context)],
) -> dict:
    assert_role_allowed(ctx.member_role, {MemberRole.OWNER, MemberRole.ADMIN, MemberRole.MEMBER})
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        return pg.create_saved_search(
            organisation_id=ctx.organisation_id,
            user_id=ctx.user.user_id,
            data=body.model_dump(),
        )
    store = get_store()
    sid = store.new_id()
    record = {
        "id": sid,
        "organisation_id": ctx.organisation_id,
        "user_id": ctx.user.user_id,
        **body.model_dump(),
        "created_at": _now_iso(),
    }
    store.saved_searches[sid] = record
    return record


@router.get("/saved-searches")
def list_saved_searches(ctx: Annotated[TenantContext, Depends(get_tenant_context)]) -> dict:
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        items = pg.list_saved_searches(ctx.organisation_id)
        return {"items": items, "total": len(items)}
    store = get_store()
    items = [s for s in store.saved_searches.values() if s["organisation_id"] == ctx.organisation_id]
    return {"items": items, "total": len(items)}
