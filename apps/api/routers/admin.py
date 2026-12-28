"""Platform-admin monitoring, ingestion trigger, and canonical dedup review routes (Postgres-wired)."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field

from apps.api.config import get_settings
from apps.api.middleware.auth import AuthenticatedUser, require_platform_admin
from apps.api.services.postgres_store import get_postgres_repo
from apps.api.services.store import _now_iso, get_store

router = APIRouter(prefix="/admin", tags=["admin"])


class DedupResolveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resolution: Literal["confirm_merge", "split"]
    note: str = Field(min_length=3, max_length=500)


@router.get("/sources/status")
def get_admin_sources_status(
    admin: Annotated[AuthenticatedUser, Depends(require_platform_admin)],
) -> dict:
    _ = admin
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        items = pg.list_data_sources()
        return {"items": items, "total": len(items)}
    store = get_store()
    items = list(store.data_sources.values())
    return {"items": items, "total": len(items)}


@router.post("/sources/{code}/trigger", status_code=202)
def trigger_source_ingestion(
    code: str,
    admin: Annotated[AuthenticatedUser, Depends(require_platform_admin)],
) -> dict:
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        src = pg.get_data_source(code)
        if not src:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Data source not found.")
        if not src.get("is_enabled") or src.get("compliance_status") != "approved":
            pg.log_audit(
                organisation_id=None,
                actor_user_id=admin.user_id,
                action="admin.source_trigger_refused",
                resource_type="data_source",
                metadata={"source_code": code, "compliance_status": src.get("compliance_status")},
            )
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Source '{code}' cannot be triggered while disabled or pending compliance review.",
            )
        return pg.enqueue_source_run(src["id"], code, admin.user_id)

    store = get_store()
    src = store.data_sources.get(code)
    if not src:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Data source not found.")
    if not src.get("is_enabled") or src.get("compliance_status") != "approved":
        store.log_audit(
            organisation_id=None,
            actor_user_id=admin.user_id,
            action="admin.source_trigger_refused",
            resource_type="data_source",
            metadata={"source_code": code, "compliance_status": src.get("compliance_status")},
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Source '{code}' cannot be triggered while disabled or pending compliance review "
                "(docs/04_DATA_SOURCE_REGISTER.md)."
            ),
        )
    run = {
        "id": store.new_id(),
        "source_code": code,
        "status": "queued",
        "records_seen": 0,
        "records_inserted": 0,
        "records_updated": 0,
        "records_unchanged": 0,
        "error_message": None,
        "started_at": _now_iso(),
        "finished_at": None,
    }
    store.ingestion_runs.append(run)
    store.log_audit(
        organisation_id=None,
        actor_user_id=admin.user_id,
        action="admin.source_triggered",
        resource_type="data_source",
        metadata={"source_code": code, "run_id": run["id"]},
    )
    return run


@router.get("/ingestion-runs")
def list_ingestion_runs(
    admin: Annotated[AuthenticatedUser, Depends(require_platform_admin)],
    source_code: str | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> dict:
    _ = admin
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        runs = pg.list_ingestion_runs(source_code=source_code, limit=limit)
        return {"items": runs, "total": len(runs)}
    store = get_store()
    runs = list(reversed(store.ingestion_runs))
    if source_code:
        runs = [r for r in runs if r["source_code"] == source_code]
    return {"items": runs[:limit], "total": len(runs)}


@router.get("/dedup-review")
def list_dedup_review_queue(
    admin: Annotated[AuthenticatedUser, Depends(require_platform_admin)],
    include_resolved: bool = False,
) -> dict:
    _ = admin
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        groups = pg.list_dedup_review_groups(include_resolved=include_resolved)
        return {"items": groups, "total": len(groups)}
    store = get_store()
    groups = [
        g
        for g in store.canonical_groups.values()
        if g.get("needs_admin_review") or (include_resolved and g.get("resolved_at"))
    ]
    return {"items": groups, "total": len(groups)}


@router.post("/dedup-review/{group_id}/resolve")
def resolve_dedup_group(
    group_id: str,
    body: DedupResolveRequest,
    admin: Annotated[AuthenticatedUser, Depends(require_platform_admin)],
) -> dict:
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        row = pg.resolve_dedup_group(
            group_id=group_id,
            resolution=body.resolution,
            note=body.note,
            admin_user_id=admin.user_id,
        )
        if not row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Canonical tender group not found.")
        return row

    store = get_store()
    group = store.canonical_groups.get(group_id)
    if not group:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Canonical tender group not found."
        )
    group["needs_admin_review"] = False
    group["resolution"] = body.resolution
    group["resolution_note"] = body.note
    group["resolved_by"] = admin.user_id
    group["resolved_at"] = _now_iso()

    for tid in group.get("candidate_tender_ids", []):
        tender = store.tenders.get(tid)
        if not tender:
            continue
        if body.resolution == "confirm_merge":
            tender["canonical_group_id"] = group_id
        tender["duplicate_state"] = "unique_or_high_conf"

    store.log_audit(
        organisation_id=None,
        actor_user_id=admin.user_id,
        action="admin.dedup_resolved",
        resource_type="canonical_tender_group",
        metadata={"group_id": group_id, "resolution": body.resolution, "note": body.note},
    )
    return group
