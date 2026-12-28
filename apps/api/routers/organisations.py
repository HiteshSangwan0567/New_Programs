"""Organisation and membership management routes with seat enforcement."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from apps.api.config import get_settings
from apps.api.middleware.auth import (
    AuthenticatedUser,
    TenantContext,
    assert_role_allowed,
    get_current_user,
    get_tenant_context,
)
from apps.api.schemas.api import MemberAddRequest, OrganisationCreate
from apps.api.schemas.common import MemberRole
from apps.api.services.postgres_store import get_postgres_repo
from apps.api.services.store import _now_iso, get_store

router = APIRouter(prefix="/organisations", tags=["organisations"])


def _mask_tax_id(value: str | None) -> str | None:
    if not value or len(value) < 4:
        return value
    return f"{'*' * (len(value) - 4)}{value[-4:]}"


@router.post("", status_code=201)
def create_organisation(
    body: OrganisationCreate,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> dict:
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        org = pg.create_organisation(
            user_id=user.user_id, email=user.email, data=body.model_dump()
        )
        return {
            **org,
            "gstin": _mask_tax_id(org.get("gstin")),
            "pan": _mask_tax_id(org.get("pan")),
            "role": MemberRole.OWNER,
        }

    store = get_store()
    with store.lock:
        if user.user_id not in store.users:
            store.users[user.user_id] = {
                "id": user.user_id,
                "email": user.email or f"{user.user_id}@unknown.local",
                "full_name": None,
                "is_platform_admin": False,
                "created_at": _now_iso(),
            }
        org_id = store.new_id()
        org = {
            "id": org_id,
            "name": body.name,
            "gstin": body.gstin,
            "pan": body.pan,
            "country_code": body.country_code.upper(),
            "state_code": body.state_code,
            "billing_email": body.billing_email or user.email,
            "status": "active",
            "is_demo": False,
            "created_at": _now_iso(),
        }
        store.organisations[org_id] = org
        store.memberships[(org_id, user.user_id)] = {
            "organisation_id": org_id,
            "user_id": user.user_id,
            "role": MemberRole.OWNER,
            "created_at": _now_iso(),
        }
        store.subscriptions[org_id] = {
            "organisation_id": org_id,
            "plan_code": "free",
            "billing_cycle": "monthly",
            "status": "active",
            "is_founding_member": False,
            "current_period_start": _now_iso(),
            "current_period_end": None,
        }
        store.log_audit(
            organisation_id=org_id,
            actor_user_id=user.user_id,
            action="org.created",
            resource_type="organisation",
            resource_id=org_id,
        )
    return {
        **org,
        "gstin": _mask_tax_id(org["gstin"]),
        "pan": _mask_tax_id(org["pan"]),
        "role": MemberRole.OWNER,
    }


@router.get("/current")
def get_current_organisation(ctx: Annotated[TenantContext, Depends(get_tenant_context)]) -> dict:
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        org = pg.get_organisation_detail(ctx.organisation_id)
        if not org:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organisation not found.")
        return {
            **org,
            "gstin": _mask_tax_id(org.get("gstin")),
            "pan": _mask_tax_id(org.get("pan")),
            "caller_role": ctx.member_role,
            "seats_used": len(org["members"]),
            "plan": pg.get_plan_for_org(ctx.organisation_id),
        }

    store = get_store()
    org = store.organisations.get(ctx.organisation_id)
    if not org:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organisation not found.")
    members = [
        {"user_id": uid, "role": m["role"], "email": store.users.get(uid, {}).get("email")}
        for (oid, uid), m in store.memberships.items()
        if oid == ctx.organisation_id
    ]
    return {
        **org,
        "gstin": _mask_tax_id(org.get("gstin")),
        "pan": _mask_tax_id(org.get("pan")),
        "caller_role": ctx.member_role,
        "seats_used": len(members),
        "members": members,
        "plan": store.get_plan_for_org(ctx.organisation_id),
    }


@router.post("/{org_id}/members", status_code=201)
def add_member(
    org_id: str,
    body: MemberAddRequest,
    ctx: Annotated[TenantContext, Depends(get_tenant_context)],
) -> dict:
    if org_id != ctx.organisation_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="X-Organisation-Id does not match target organisation.",
        )
    assert_role_allowed(ctx.member_role, {MemberRole.OWNER, MemberRole.ADMIN})
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        plan = pg.get_plan_for_org(org_id)
        seat_limit = int(plan["entitlements"].get("seats", 1))
        detail = pg.get_organisation_detail(org_id)
        if detail and len(detail["members"]) >= seat_limit:
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail=f"Plan seat limit ({seat_limit}) reached. Upgrade to add more members.",
            )
        return pg.add_org_member(
            organisation_id=org_id,
            email=body.email,
            role=str(body.role),
            invited_by=ctx.user.user_id,
        )

    store = get_store()
    with store.lock:
        plan = store.get_plan_for_org(org_id)
        seat_limit = int(plan["entitlements"].get("seats", 1))
        current_seats = sum(1 for (oid, _) in store.memberships if oid == org_id)
        if current_seats >= seat_limit:
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail=f"Plan seat limit ({seat_limit}) reached. Upgrade to add more members.",
            )
        target_user = next(
            (u for u in store.users.values() if u.get("email", "").lower() == body.email.lower()),
            None,
        )
        if not target_user:
            target_id = store.new_id()
            target_user = {
                "id": target_id,
                "email": body.email.lower(),
                "full_name": None,
                "is_platform_admin": False,
                "created_at": _now_iso(),
            }
            store.users[target_id] = target_user
        store.memberships[(org_id, target_user["id"])] = {
            "organisation_id": org_id,
            "user_id": target_user["id"],
            "role": body.role,
            "invited_by": ctx.user.user_id,
            "created_at": _now_iso(),
        }
        store.log_audit(
            organisation_id=org_id,
            actor_user_id=ctx.user.user_id,
            action="org.member_added",
            resource_type="organisation_member",
            metadata={"invited_user_id": target_user["id"], "role": str(body.role)},
        )
    return {"organisation_id": org_id, "user_id": target_user["id"], "email": target_user["email"], "role": body.role}


@router.delete("/{org_id}/members/{user_id}")
def remove_member(
    org_id: str,
    user_id: str,
    ctx: Annotated[TenantContext, Depends(get_tenant_context)],
) -> dict:
    if org_id != ctx.organisation_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-organisation access denied.")
    assert_role_allowed(ctx.member_role, {MemberRole.OWNER, MemberRole.ADMIN})
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        outcome = pg.remove_org_member(
            organisation_id=org_id, target_user_id=user_id, actor_user_id=ctx.user.user_id
        )
        if outcome == "not_found":
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member not found.")
        if outcome == "last_owner":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot remove the last organisation owner.",
            )
        return {"removed": True, "organisation_id": org_id, "user_id": user_id}

    store = get_store()
    with store.lock:
        target = store.memberships.get((org_id, user_id))
        if not target:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member not found.")
        if target["role"] == MemberRole.OWNER:
            owner_count = sum(
                1 for (oid, _), m in store.memberships.items() if oid == org_id and m["role"] == MemberRole.OWNER
            )
            if owner_count <= 1:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Cannot remove the last organisation owner.",
                )
        del store.memberships[(org_id, user_id)]
        store.log_audit(
            organisation_id=org_id,
            actor_user_id=ctx.user.user_id,
            action="org.member_removed",
            resource_type="organisation_member",
            metadata={"removed_user_id": user_id},
        )
    return {"removed": True, "organisation_id": org_id, "user_id": user_id}
