"""User notification inbox, read-state, and digest preference routes (Postgres-wired)."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field

from apps.api.config import get_settings
from apps.api.middleware.auth import AuthenticatedUser, get_current_user
from apps.api.services.postgres_store import get_postgres_repo
from apps.api.services.store import _now_iso, get_store

router = APIRouter(prefix="/notifications", tags=["notifications"])


class NotificationPrefsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    daily_digest: bool | None = None
    amendments: bool | None = None
    deadline_days: list[int] | None = Field(default=None, max_length=6)
    digest_frequency: Literal["daily", "weekly", "off"] | None = None


@router.get("")
def list_notifications(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> dict:
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        return pg.list_notifications(user.user_id)
    store = get_store()
    items = [n for n in store.notifications.values() if n["user_id"] == user.user_id]
    items.sort(key=lambda n: n.get("created_at", ""), reverse=True)
    unread = sum(1 for n in items if n.get("read_at") is None)
    return {"items": items, "total": len(items), "unread_count": unread}


@router.patch("/{notification_id}/read")
def mark_notification_read(
    notification_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> dict:
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        row = pg.mark_notification_read(notification_id, user.user_id)
        if not row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")
        return row
    store = get_store()
    row = store.notifications.get(notification_id)
    if not row or row["user_id"] != user.user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")
    row["read_at"] = _now_iso()
    row["status"] = "read"
    return row


@router.patch("/preferences")
def update_notification_preferences(
    body: NotificationPrefsRequest,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> dict:
    updates = body.model_dump(exclude_unset=True)
    pg = get_postgres_repo(get_settings().database_url)
    if pg is not None:
        prefs = pg.update_notification_prefs(user.user_id, updates)
        if prefs is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User profile not found.")
        return {"user_id": user.user_id, "preferences": prefs}
    store = get_store()
    current = store.notification_prefs.setdefault(
        user.user_id,
        {
            "daily_digest": True,
            "amendments": True,
            "deadline_days": [7, 3, 1],
            "digest_frequency": "daily",
        },
    )
    current.update(updates)
    return {"user_id": user.user_id, "preferences": current}
