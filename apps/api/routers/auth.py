"""Auth profile bootstrap and current-session introspection routes."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from apps.api.config import get_settings
from apps.api.middleware.auth import AuthenticatedUser, get_current_user
from apps.api.schemas.api import UserProfileCreate
from apps.api.services.postgres_store import get_postgres_repo
from apps.api.services.store import get_store

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/profile", status_code=201)
def bootstrap_profile(
    body: UserProfileCreate,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> dict:
    """Create/sync user profile and bootstrap default organisation on first signup."""
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        result = pg.bootstrap_user_org(
            user_id=user.user_id,
            email=user.email or f"{user.user_id}@unknown.local",
            full_name=body.full_name,
            organisation_name=body.organisation_name,
            state_code=body.state_code,
        )
        active_org_id = result["memberships"][0]["organisation_id"]
        return {
            "user": result["user"],
            "memberships": result["memberships"],
            "active_organisation_id": active_org_id,
            "plan": pg.get_plan_for_org(active_org_id),
        }

    store = get_store()
    result = store.bootstrap_user_org(
        user_id=user.user_id,
        email=user.email,
        full_name=body.full_name,
        organisation_name=body.organisation_name,
        state_code=body.state_code,
    )
    active_org_id = result["memberships"][0]["organisation_id"]
    plan = store.get_plan_for_org(active_org_id)
    return {
        "user": result["user"],
        "memberships": result["memberships"],
        "active_organisation_id": active_org_id,
        "plan": plan,
    }


@router.get("/me")
def get_me(user: Annotated[AuthenticatedUser, Depends(get_current_user)]) -> dict:
    """Return authenticated user profile, org memberships, and active plan entitlements."""
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        profile = pg.get_user(user.user_id) or {
            "id": user.user_id,
            "email": user.email,
            "full_name": None,
            "is_platform_admin": False,
        }
        memberships = pg.get_user_memberships(user.user_id)
        active_org_id = memberships[0]["organisation_id"] if memberships else None
        plan = pg.get_plan_for_org(active_org_id) if active_org_id else pg.list_plans()[0]
        return {
            "user": profile,
            "memberships": memberships,
            "active_organisation_id": active_org_id,
            "plan": plan,
        }

    store = get_store()
    profile = store.users.get(user.user_id) or {
        "id": user.user_id,
        "email": user.email,
        "full_name": None,
        "is_platform_admin": False,
    }
    memberships = store.get_user_memberships(user.user_id)
    active_org_id = memberships[0]["organisation_id"] if memberships else None
    plan = store.get_plan_for_org(active_org_id) if active_org_id else store.plans["free"]
    return {
        "user": profile,
        "memberships": memberships,
        "active_organisation_id": active_org_id,
        "plan": plan,
    }
