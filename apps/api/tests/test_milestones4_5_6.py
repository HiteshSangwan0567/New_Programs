"""Tests for Milestones 4, 5, and 6 (AI extraction, eval harness, diffs, digests, webhooks, 48/48 API parity)."""

from __future__ import annotations

import asyncio
import copy
import hashlib
import hmac
import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi import HTTPException

from ai.evaluation.harness import evaluate_predictions
from apps.api.main import app
from apps.api.middleware.auth import AuthenticatedUser, get_tenant_context
from apps.api.routers import analysis, auth, billing, notifications
from apps.api.routers.billing import CheckoutRequest, verify_razorpay_signature
from apps.api.routers.notifications import NotificationPrefsRequest
from apps.api.schemas.api import SaveTenderRequest, UserProfileCreate
from apps.api.schemas.extraction import TenderExtraction
from apps.api.services.store import DEMO_TENDER_IT_ID, DEMO_TENDER_PMU_ID, reset_store_for_tests
from workers.amendments.diff import diff_tender_versions, record_amendments_and_notify
from workers.extraction.pipeline import (
    BudgetExceededError,
    BudgetTracker,
    ExtractionProvider,
    LlmProviderNotConfiguredError,
    PageText,
    UnconfiguredExtractionProvider,
    classify_document,
    detect_conflicts,
    parse_indian_amount_inr,
    run_extraction_pipeline,
)
from workers.notifications.digest import (
    EmailProviderNotConfiguredError,
    build_daily_digest,
    send_digest_via_resend,
)

SAMPLE_PATH = Path(__file__).resolve().parents[3] / "ai" / "extraction" / "sample_extraction_demo.json"


class _StubProvider(ExtractionProvider):
    provider_name = "stub"
    model_name = "stub-v1"

    def __init__(self, payload: dict[str, Any]) -> None:
        self._payload = payload
        self.calls = 0

    def extract_structured(
        self, *, tender_id: str, pages: list[PageText], doc_sha256: str, prompt_version: str
    ) -> dict[str, Any]:
        _ = (tender_id, pages, doc_sha256, prompt_version)
        self.calls += 1
        return copy.deepcopy(self._payload)


class _FakeRequest:
    def __init__(self, body: bytes) -> None:
        self._body = body

    async def body(self) -> bytes:
        return self._body


def _sample_dict() -> dict[str, Any]:
    return json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))


def test_classifier_and_inr_parser() -> None:
    assert classify_document("Corrigendum_2.pdf", "Extension of bid date")[0] == "CORRIGENDUM"
    assert classify_document("BOQ_Sheet.xlsx", "Schedule of rates")[0] == "BOQ"
    assert classify_document("Notice.pdf", "Notice Inviting Tender for MIS")[0] == "NIT"
    assert classify_document("RFP_IT.pdf", "Request for Proposal")[0] == "RFP"

    assert parse_indian_amount_inr("Estimated cost: INR 2.50 Crore") == 25_000_000.0
    assert parse_indian_amount_inr("EMD Rs. 5 Lakh only") == 500_000.0
    assert parse_indian_amount_inr("Tender fee ₹12,500") == 12_500.0
    assert parse_indian_amount_inr("No monetary amount here") is None


def test_extraction_pipeline_honest_stub_cache_ocr_budget_and_conflicts() -> None:
    pages = [PageText(page_number=1, text="DEMO RFP text", is_ocr=True)]
    cache: dict[str, dict[str, Any]] = {}
    budget = BudgetTracker(monthly_budget_inr=6.0)

    with pytest.raises(LlmProviderNotConfiguredError):
        run_extraction_pipeline(
            tender_id="t1",
            pages=pages,
            doc_sha256="h1",
            provider=UnconfiguredExtractionProvider(),
            cache=cache,
            budget=budget,
        )

    base = _sample_dict()
    provider = _StubProvider(base)
    first, hit1 = run_extraction_pipeline(
        tender_id="t1",
        pages=pages,
        doc_sha256="h1",
        provider=provider,
        cache=cache,
        budget=budget,
        estimated_cost_inr=4.0,
    )
    assert hit1 is False
    assert first.confidence == 0.85  # OCR cap applied
    assert provider.calls == 1

    # Second call hits cache -> 0 extra provider calls or spend
    second, hit2 = run_extraction_pipeline(
        tender_id="t1",
        pages=pages,
        doc_sha256="h1",
        provider=provider,
        cache=cache,
        budget=budget,
        estimated_cost_inr=4.0,
    )
    assert hit2 is True
    assert second.tender_id == first.tender_id
    assert provider.calls == 1

    # New document exceeding ₹6.00 cap triggers budget breaker
    with pytest.raises(BudgetExceededError):
        run_extraction_pipeline(
            tender_id="t2",
            pages=pages,
            doc_sha256="h2",
            provider=provider,
            cache=cache,
            budget=budget,
            estimated_cost_inr=4.0,
        )

    # Conflict detector flags revised EMD
    updated_dict = copy.deepcopy(base)
    updated_dict["financial"]["emd"] = {
        "value": 300_000,
        "raw_text": "INR 3 Lakh",
        "evidence_page": 2,
        "clause_ref": "Corr 1",
        "confidence": 0.95,
    }
    prev_dict = copy.deepcopy(base)
    prev_dict["financial"]["emd"] = {
        "value": 500_000,
        "raw_text": "INR 5 Lakh",
        "evidence_page": 1,
        "clause_ref": "NIT",
        "confidence": 0.95,
    }
    conflicts = detect_conflicts(
        TenderExtraction.model_validate(prev_dict),
        TenderExtraction.model_validate(updated_dict),
    )
    assert len(conflicts) == 1
    assert conflicts[0].field_path == "financial.emd"
    assert conflicts[0].severity == "critical"


def test_gold_eval_harness_all_7_gates() -> None:
    pred = _sample_dict()
    pred["dates"]["submission_deadline"] = {
        "value": "2027-01-15T17:00:00+05:30",
        "raw_text": "15 Jan 2027",
        "evidence_page": 1,
        "clause_ref": "NIT",
        "has_explicit_time": True,
        "confidence": 0.99,
    }
    pred["financial"]["emd"] = {
        "value": 500_000,
        "raw_text": "₹5 Lakh",
        "evidence_page": 2,
        "clause_ref": "NIT",
        "confidence": 0.99,
    }
    gold = [
        {
            "doc_id": "g1",
            "ground_truth": {
                "title": pred["identification"]["title"],
                "submission_deadline": "2027-01-15T17:00:00+05:30",
                "emd": 500_000,
                "estimated_value": 25_000_000,
                "mandatory_certifications": ["ISO_27001"],
            },
        }
    ]
    report = evaluate_predictions(
        gold,
        {"g1": pred},
        duplicate_detection_precision=0.99,
        alert_delivery_success=0.995,
    )
    assert report.all_passed is True
    assert report.metrics["critical_source_page_attribution"] == 1.0


def test_analysis_api_quota_and_demo_extraction() -> None:
    store = reset_store_for_tests(load_demo_data=True)
    user = AuthenticatedUser(user_id="u-m4", email="u@m4.test")
    boot = auth.bootstrap_profile(UserProfileCreate(full_name="Founder"), user)
    ctx = get_tenant_context(user=user, x_organisation_id=boot["active_organisation_id"])

    # Free plan has 0 AI quota -> 402
    with pytest.raises(HTTPException) as quota_exc:
        analysis.analyse_tender(DEMO_TENDER_IT_ID, ctx)
    assert quota_exc.value.status_code == 402

    # Upgrade to professional; without LLM_API_KEY fails honestly with 501
    store.subscriptions[ctx.organisation_id]["plan_code"] = "professional"
    with pytest.raises(HTTPException) as llm_exc:
        analysis.analyse_tender(DEMO_TENDER_IT_ID, ctx)
    assert llm_exc.value.status_code == 501

    demo_ext = analysis.get_tender_extraction(DEMO_TENDER_IT_ID, ctx)
    assert demo_ext["is_demo"] is True
    with pytest.raises(HTTPException) as missing_exc:
        analysis.get_tender_extraction(DEMO_TENDER_PMU_ID, ctx)
    assert missing_exc.value.status_code == 404


def test_amendment_diff_digest_and_notifications_api() -> None:
    store = reset_store_for_tests(load_demo_data=True)
    user = AuthenticatedUser(user_id="u-m5", email="u@m5.test")
    boot = auth.bootstrap_profile(UserProfileCreate(full_name="Founder"), user)
    ctx = get_tenant_context(user=user, x_organisation_id=boot["active_organisation_id"])

    # Save tender so user receives amendment notifications
    from apps.api.routers import intelligence

    intelligence.save_tender(DEMO_TENDER_IT_ID, SaveTenderRequest(), ctx)
    old_snap = copy.deepcopy(store.tenders[DEMO_TENDER_IT_ID])
    new_snap = copy.deepcopy(old_snap)
    new_snap["emd_amount"] = 300_000.0
    new_snap["submission_deadline_at"] = (datetime.now(UTC) + timedelta(days=3)).isoformat()
    store.tenders[DEMO_TENDER_IT_ID].update(new_snap)

    diffs = diff_tender_versions(old_snap, new_snap)
    assert len(diffs) == 2
    assert record_amendments_and_notify(store, DEMO_TENDER_IT_ID, diffs) == 2
    # Idempotent replay creates 0 duplicate notifications
    assert record_amendments_and_notify(store, DEMO_TENDER_IT_ID, diffs) == 0

    inbox = notifications.list_notifications(user)
    assert inbox["total"] == 2
    assert inbox["unread_count"] == 2

    first_id = inbox["items"][0]["id"]
    notifications.mark_notification_read(first_id, user)
    assert notifications.list_notifications(user)["unread_count"] == 1

    prefs = notifications.update_notification_preferences(
        NotificationPrefsRequest(daily_digest=True, deadline_days=[7, 1]),
        user,
    )
    assert prefs["preferences"]["deadline_days"] == [7, 1]

    digest = build_daily_digest(
        store,
        user_id=user.user_id,
        organisation_id=ctx.organisation_id,
        recipient_email="u@m5.test",
        digest_date=date(2026, 12, 28),
    )
    assert digest.closing_soon_count == 1
    assert digest.amendments_count >= 1
    with pytest.raises(EmailProviderNotConfiguredError):
        send_digest_via_resend(digest, resend_api_key="")


def test_razorpay_checkout_hmac_and_idempotent_webhook(monkeypatch: pytest.MonkeyPatch) -> None:
    store = reset_store_for_tests(load_demo_data=True)
    user = AuthenticatedUser(user_id="u-pay", email="pay@m5.test")
    boot = auth.bootstrap_profile(UserProfileCreate(full_name="Buyer"), user)
    ctx = get_tenant_context(user=user, x_organisation_id=boot["active_organisation_id"])

    # Unconfigured Razorpay checkout returns 501 with server-quoted price (₹24,999 annual Pro)
    monkeypatch.delenv("RAZORPAY_KEY_ID", raising=False)
    with pytest.raises(HTTPException) as ck_exc:
        billing.create_billing_checkout(
            CheckoutRequest(plan_code="professional", billing_cycle="annual"), ctx
        )
    assert ck_exc.value.status_code == 501
    assert ck_exc.value.detail["server_quoted_amount_inr"] == 24999

    secret = "test_razorpay_secret_only"
    monkeypatch.setenv("RAZORPAY_WEBHOOK_SECRET", secret)
    body = json.dumps(
        {
            "event": "subscription.activated",
            "payload": {
                "subscription": {
                    "entity": {
                        "id": "sub_test_001",
                        "notes": {
                            "organisation_id": ctx.organisation_id,
                            "plan_code": "professional",
                        },
                    }
                }
            },
        }
    ).encode("utf-8")
    valid_sig = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()

    assert verify_razorpay_signature(body, valid_sig, secret) is True
    assert verify_razorpay_signature(body, "bad_sig", secret) is False

    # Invalid signature rejected with 401
    with pytest.raises(HTTPException) as bad_exc:
        asyncio.run(
            billing.handle_razorpay_webhook(
                _FakeRequest(body), x_razorpay_signature="bad", x_razorpay_event_id="evt_1"
            )
        )
    assert bad_exc.value.status_code == 401

    # Valid signature upgrades org subscription once
    res1 = asyncio.run(
        billing.handle_razorpay_webhook(
            _FakeRequest(body), x_razorpay_signature=valid_sig, x_razorpay_event_id="evt_1"
        )
    )
    assert res1["status"] == "processed"
    assert store.subscriptions[ctx.organisation_id]["plan_code"] == "professional"
    assert store.subscriptions[ctx.organisation_id]["status"] == "active"

    # Replayed event_id is ignored idempotently
    res2 = asyncio.run(
        billing.handle_razorpay_webhook(
            _FakeRequest(body), x_razorpay_signature=valid_sig, x_razorpay_event_id="evt_1"
        )
    )
    assert res2["status"] == "duplicate_ignored"


def test_all_48_documented_openapi_operations_exist() -> None:
    schema = app.openapi()
    ops = [
        (method.upper(), path)
        for path, methods in schema["paths"].items()
        for method in methods
        if method.lower() in {"get", "post", "patch", "put", "delete"}
    ]
    assert len(ops) == 48, f"Expected 48 operations matching 07_API_SPECIFICATION.md, got {len(ops)}"
