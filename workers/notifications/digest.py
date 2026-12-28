"""Daily morning intelligence digest builder and Resend adapter boundary (Milestone 5)."""

from __future__ import annotations

import html
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any

from apps.api.services.store import AppStore


class EmailProviderNotConfiguredError(RuntimeError):
    """Raised when attempting live email dispatch without RESEND_API_KEY."""


@dataclass(frozen=True)
class DigestPayload:
    user_id: str
    recipient_email: str
    subject: str
    html_body: str
    text_body: str
    dedup_key: str
    closing_soon_count: int
    amendments_count: int


def build_daily_digest(
    store: AppStore,
    *,
    user_id: str,
    organisation_id: str,
    recipient_email: str,
    digest_date: date | None = None,
) -> DigestPayload:
    """Assemble an escaped, idempotent daily digest summarizing saved deadlines and amendments."""
    target_date = digest_date or datetime.now(UTC).date()
    now = datetime.now(UTC)
    horizon = now + timedelta(days=7)

    closing_soon: list[dict[str, Any]] = []
    amendments: list[dict[str, Any]] = []

    for saved in store.saved_tenders.values():
        if saved["organisation_id"] != organisation_id:
            continue
        t = store.tenders.get(saved["tender_id"])
        if not t:
            continue
        dl_raw = t.get("submission_deadline_at")
        if dl_raw:
            dl_dt = datetime.fromisoformat(dl_raw)
            if now <= dl_dt <= horizon:
                closing_soon.append(t)
        for ev in store.tender_events.get(t["id"], []):
            det_raw = ev.get("detected_at")
            if det_raw and (now - datetime.fromisoformat(det_raw)).days <= 1:
                amendments.append({"tender": t, "event": ev})

    subject = (
        f"BidSutra Brief ({target_date.isoformat()}): "
        f"{len(closing_soon)} closing soon · {len(amendments)} amendment(s)"
    )

    text_lines = [
        f"BidSutra Daily Intelligence Brief — {target_date.isoformat()}",
        "",
        f"Closing within 7 days: {len(closing_soon)}",
    ]
    for t in closing_soon:
        text_lines.append(f"  - {t['title']} (Deadline: {t.get('submission_deadline_at')}) {t['official_url']}")

    text_lines.append("")
    text_lines.append(f"Recent amendments (24h): {len(amendments)}")
    for item in amendments:
        text_lines.append(f"  - {item['tender']['title']}: {item['event']['summary']}")

    text_lines.extend(
        [
            "",
            (
                "Disclaimer: BidSutra is an independent private information service. "
                "Always verify deadlines and corrigenda directly on the official portal."
            ),
        ]
    )

    closing_html = "".join(
        f"<li><strong>{html.escape(t['title'])}</strong> — "
        f"{html.escape(str(t.get('submission_deadline_at') or 'Unverified'))} "
        f'(<a href="{html.escape(t["official_url"])}">Official portal</a>)</li>'
        for t in closing_soon
    ) or "<li>No saved tenders closing in the next 7 days.</li>"

    amend_html = "".join(
        f"<li><strong>{html.escape(i['tender']['title'])}</strong>: "
        f"{html.escape(i['event']['summary'])}</li>"
        for i in amendments
    ) or "<li>No new amendments detected in the last 24 hours.</li>"

    html_body = (
        f"<h1>BidSutra Daily Brief ({html.escape(target_date.isoformat())})</h1>"
        f"<h2>Closing within 7 days ({len(closing_soon)})</h2><ul>{closing_html}</ul>"
        f"<h2>Recent amendments ({len(amendments)})</h2><ul>{amend_html}</ul>"
        "<p><small>Disclaimer: Independent private information service. "
        "Official portal documents prevail.</small></p>"
    )

    return DigestPayload(
        user_id=user_id,
        recipient_email=recipient_email,
        subject=subject,
        html_body=html_body,
        text_body="\n".join(text_lines),
        dedup_key=f"digest:{user_id}:{organisation_id}:{target_date.isoformat()}",
        closing_soon_count=len(closing_soon),
        amendments_count=len(amendments),
    )


def send_digest_via_resend(payload: DigestPayload, *, resend_api_key: str) -> dict[str, Any]:
    """Honest Resend boundary — refuses to pretend mail was delivered without RESEND_API_KEY."""
    if not resend_api_key:
        raise EmailProviderNotConfiguredError(
            "RESEND_API_KEY is not configured; digest built but not dispatched."
        )
    raise NotImplementedError(
        "Wire HTTPS POST https://api.resend.com/emails with httpx when deploying with live credentials."
    )
