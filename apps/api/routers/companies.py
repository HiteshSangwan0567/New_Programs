"""Company intelligence profile, experience, certification, and private vault routes."""

from __future__ import annotations

import re
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from apps.api.config import get_settings
from apps.api.middleware.auth import TenantContext, assert_role_allowed, get_tenant_context
from apps.api.schemas.api import (
    CertificationCreateRequest,
    CompanyCreateRequest,
    CompanyUpdateRequest,
    DocumentMetadataCreateRequest,
    DocumentUploadUrlRequest,
    ExperienceCreateRequest,
)
from apps.api.schemas.common import MemberRole
from apps.api.services.postgres_store import get_postgres_repo
from apps.api.services.store import _now_iso, get_store

router = APIRouter(prefix="/companies", tags=["companies"])

WRITE_ROLES = {MemberRole.OWNER, MemberRole.ADMIN, MemberRole.MEMBER}


def _safe_filename(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("._")
    return cleaned[:120] or "document"


def _require_company(company_id: str, org_id: str) -> dict:
    store = get_store()
    comp = store.companies.get(company_id)
    if not comp or comp["organisation_id"] != org_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company profile not found.")
    return comp


@router.post("", status_code=201)
def create_company(
    body: CompanyCreateRequest,
    ctx: Annotated[TenantContext, Depends(get_tenant_context)],
) -> dict:
    assert_role_allowed(ctx.member_role, WRITE_ROLES)
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        plan = pg.get_plan_for_org(ctx.organisation_id)
        max_profiles = int(plan["entitlements"].get("company_profiles", 1))
        existing_count = len(pg.list_companies(ctx.organisation_id))
        if existing_count >= max_profiles:
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail=f"Plan company profile limit ({max_profiles}) reached.",
            )
        return pg.create_company(
            organisation_id=ctx.organisation_id,
            actor_user_id=ctx.user.user_id,
            data=body.model_dump(),
        )

    store = get_store()
    with store.lock:
        plan = store.get_plan_for_org(ctx.organisation_id)
        max_profiles = int(plan["entitlements"].get("company_profiles", 1))
        existing_count = sum(
            1 for c in store.companies.values() if c["organisation_id"] == ctx.organisation_id
        )
        if existing_count >= max_profiles:
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail=f"Plan company profile limit ({max_profiles}) reached.",
            )
        comp_id = store.new_id()
        record = {
            "id": comp_id,
            "organisation_id": ctx.organisation_id,
            **body.model_dump(),
            "country_code": body.country_code.upper(),
            "currency_code": body.currency_code.upper(),
            "is_demo": False,
            "created_at": _now_iso(),
            "updated_at": _now_iso(),
        }
        store.companies[comp_id] = record
        store.log_audit(
            organisation_id=ctx.organisation_id,
            actor_user_id=ctx.user.user_id,
            action="company.created",
            resource_type="company_profile",
            resource_id=comp_id,
        )
    return record


@router.get("")
def list_companies(ctx: Annotated[TenantContext, Depends(get_tenant_context)]) -> dict:
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        items = pg.list_companies(ctx.organisation_id)
        return {"items": items, "total": len(items)}
    store = get_store()
    items = [c for c in store.companies.values() if c["organisation_id"] == ctx.organisation_id]
    return {"items": items, "total": len(items)}


@router.get("/{company_id}")
def get_company(
    company_id: str,
    ctx: Annotated[TenantContext, Depends(get_tenant_context)],
) -> dict:
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        comp = pg.get_company_full(company_id, ctx.organisation_id)
        if not comp:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company profile not found.")
        return comp
    comp = _require_company(company_id, ctx.organisation_id)
    store = get_store()
    exps = [
        e
        for e in store.experiences.values()
        if e["company_id"] == company_id and e["organisation_id"] == ctx.organisation_id
    ]
    certs = [
        c
        for c in store.certifications.values()
        if c["company_id"] == company_id and c["organisation_id"] == ctx.organisation_id
    ]
    docs = [
        d
        for d in store.company_documents.values()
        if d["company_id"] == company_id and d["organisation_id"] == ctx.organisation_id
    ]
    return {**comp, "experience": exps, "certifications": certs, "documents": docs}


@router.patch("/{company_id}")
def update_company(
    company_id: str,
    body: CompanyUpdateRequest,
    ctx: Annotated[TenantContext, Depends(get_tenant_context)],
) -> dict:
    assert_role_allowed(ctx.member_role, WRITE_ROLES)
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        updated = pg.update_company(
            company_id=company_id,
            organisation_id=ctx.organisation_id,
            actor_user_id=ctx.user.user_id,
            updates=body.model_dump(exclude_unset=True),
        )
        if not updated:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company profile not found.")
        return updated
    store = get_store()
    with store.lock:
        comp = _require_company(company_id, ctx.organisation_id)
        updates = body.model_dump(exclude_unset=True)
        comp.update(updates)
        comp["updated_at"] = _now_iso()
        store.log_audit(
            organisation_id=ctx.organisation_id,
            actor_user_id=ctx.user.user_id,
            action="company.updated",
            resource_type="company_profile",
            resource_id=company_id,
            metadata={"fields": sorted(updates.keys())},
        )
    return comp


@router.post("/{company_id}/experience", status_code=201)
def add_experience(
    company_id: str,
    body: ExperienceCreateRequest,
    ctx: Annotated[TenantContext, Depends(get_tenant_context)],
) -> dict:
    assert_role_allowed(ctx.member_role, WRITE_ROLES)
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        if not pg.get_company(company_id, ctx.organisation_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company profile not found.")
        return pg.add_company_experience(
            organisation_id=ctx.organisation_id,
            company_id=company_id,
            data=body.model_dump(mode="json"),
        )
    _require_company(company_id, ctx.organisation_id)
    store = get_store()
    exp_id = store.new_id()
    record = {
        "id": exp_id,
        "organisation_id": ctx.organisation_id,
        "company_id": company_id,
        **body.model_dump(mode="json"),
        "created_at": _now_iso(),
    }
    store.experiences[exp_id] = record
    return record


@router.delete("/{company_id}/experience/{exp_id}")
def delete_experience(
    company_id: str,
    exp_id: str,
    ctx: Annotated[TenantContext, Depends(get_tenant_context)],
) -> dict:
    assert_role_allowed(ctx.member_role, WRITE_ROLES)
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        if not pg.delete_company_experience(
            organisation_id=ctx.organisation_id, company_id=company_id, exp_id=exp_id
        ):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Experience record not found.")
        return {"deleted": True, "id": exp_id}
    _require_company(company_id, ctx.organisation_id)
    store = get_store()
    exp = store.experiences.get(exp_id)
    if not exp or exp["company_id"] != company_id or exp["organisation_id"] != ctx.organisation_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Experience record not found.")
    del store.experiences[exp_id]
    return {"deleted": True, "id": exp_id}


@router.post("/{company_id}/certifications", status_code=201)
def add_certification(
    company_id: str,
    body: CertificationCreateRequest,
    ctx: Annotated[TenantContext, Depends(get_tenant_context)],
) -> dict:
    assert_role_allowed(ctx.member_role, WRITE_ROLES)
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        if not pg.get_company(company_id, ctx.organisation_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company profile not found.")
        return pg.add_company_certification(
            organisation_id=ctx.organisation_id,
            company_id=company_id,
            data=body.model_dump(mode="json"),
        )
    _require_company(company_id, ctx.organisation_id)
    store = get_store()
    cert_id = store.new_id()
    record = {
        "id": cert_id,
        "organisation_id": ctx.organisation_id,
        "company_id": company_id,
        **body.model_dump(mode="json"),
        "verified_status": "self_declared",
        "created_at": _now_iso(),
    }
    store.certifications[cert_id] = record
    return record


@router.post("/{company_id}/documents/upload-url")
def create_upload_url(
    company_id: str,
    body: DocumentUploadUrlRequest,
    ctx: Annotated[TenantContext, Depends(get_tenant_context)],
) -> dict:
    assert_role_allowed(ctx.member_role, WRITE_ROLES)
    settings = get_settings()
    pg = get_postgres_repo(settings.database_url)
    if pg is not None:
        if not pg.get_company(company_id, ctx.organisation_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company profile not found.")
    else:
        _require_company(company_id, ctx.organisation_id)
    store = get_store()
    storage_path = f"{ctx.organisation_id}/{company_id}/{store.new_id()}-{_safe_filename(body.file_name)}"
    if not settings.supabase_url:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail={
                "code": "STORAGE_NOT_CONFIGURED",
                "message": "Private Supabase Storage is not configured yet. Metadata path prepared only.",
                "bucket": settings.supabase_company_bucket,
                "storage_path": storage_path,
            },
        )
    return {
        "bucket": settings.supabase_company_bucket,
        "storage_path": storage_path,
        "expires_in_seconds": 300,
        "upload_url": None,
        "note": "Wire Supabase Python Storage create_signed_upload_url in cloud deployment.",
    }


@router.post("/{company_id}/documents", status_code=201)
def register_document_metadata(
    company_id: str,
    body: DocumentMetadataCreateRequest,
    ctx: Annotated[TenantContext, Depends(get_tenant_context)],
) -> dict:
    assert_role_allowed(ctx.member_role, WRITE_ROLES)
    expected_prefix = f"{ctx.organisation_id}/{company_id}/"
    if not body.storage_path.startswith(expected_prefix) or ".." in body.storage_path:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="storage_path must be scoped strictly under caller organisation/company prefix.",
        )
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        if not pg.get_company(company_id, ctx.organisation_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company profile not found.")
        return pg.register_company_document(
            organisation_id=ctx.organisation_id,
            company_id=company_id,
            uploaded_by=ctx.user.user_id,
            data=body.model_dump(mode="json"),
        )
    _require_company(company_id, ctx.organisation_id)
    store = get_store()
    doc_id = store.new_id()
    record = {
        "id": doc_id,
        "organisation_id": ctx.organisation_id,
        "company_id": company_id,
        **body.model_dump(mode="json"),
        "uploaded_by": ctx.user.user_id,
        "created_at": _now_iso(),
    }
    store.company_documents[doc_id] = record
    store.log_audit(
        organisation_id=ctx.organisation_id,
        actor_user_id=ctx.user.user_id,
        action="company_document.registered",
        resource_type="company_document",
        resource_id=doc_id,
    )
    return record


@router.get("/{company_id}/documents/{doc_id}/signed-url")
def get_document_signed_url(
    company_id: str,
    doc_id: str,
    ctx: Annotated[TenantContext, Depends(get_tenant_context)],
) -> dict:
    settings = get_settings()
    pg = get_postgres_repo(settings.database_url)
    if pg is not None:
        doc = pg.get_company_document(doc_id, company_id, ctx.organisation_id)
        if not doc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
        pg.log_audit(
            organisation_id=ctx.organisation_id,
            actor_user_id=ctx.user.user_id,
            action="company_document.signed_url_requested",
            resource_type="company_document",
            resource_id=doc_id,
        )
    else:
        _require_company(company_id, ctx.organisation_id)
        store = get_store()
        doc = store.company_documents.get(doc_id)
        if not doc or doc["company_id"] != company_id or doc["organisation_id"] != ctx.organisation_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
        store.log_audit(
            organisation_id=ctx.organisation_id,
            actor_user_id=ctx.user.user_id,
            action="company_document.signed_url_requested",
            resource_type="company_document",
            resource_id=doc_id,
        )
    if not settings.supabase_url:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="Private Supabase Storage is not configured; refusing to return an unsigned URL.",
        )
    return {
        "document_id": doc_id,
        "bucket": settings.supabase_company_bucket,
        "storage_path": doc["storage_path"],
        "expires_in_seconds": 120,
        "signed_url": None,
        "note": "Wire Supabase Python Storage create_signed_url in cloud deployment step.",
    }
