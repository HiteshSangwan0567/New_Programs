"""Gold-standard evaluation harness measuring BidSutra's 7 launch quality gates."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

LAUNCH_GATES: dict[str, float] = {
    "title_accuracy": 0.98,
    "deadline_accuracy": 0.99,
    "financial_accuracy": 0.95,
    "mandatory_clause_recall": 0.95,
    "critical_source_page_attribution": 1.00,
    "duplicate_detection_precision": 0.98,
    "alert_delivery_success": 0.99,
}


@dataclass(frozen=True)
class EvaluationReport:
    sample_count: int
    metrics: dict[str, float]
    passed_gates: dict[str, bool]
    all_passed: bool


def evaluate_predictions(
    gold_records: list[dict[str, Any]],
    predictions_by_doc_id: dict[str, dict[str, Any]],
    *,
    duplicate_detection_precision: float = 0.0,
    alert_delivery_success: float = 0.0,
) -> EvaluationReport:
    """Score extracted predictions against manually verified gold_schema.json records."""
    if not gold_records:
        empty_metrics = {k: 0.0 for k in LAUNCH_GATES}
        return EvaluationReport(
            sample_count=0,
            metrics=empty_metrics,
            passed_gates={k: False for k in LAUNCH_GATES},
            all_passed=False,
        )

    title_hits = 0
    deadline_hits = 0
    financial_total = 0
    financial_hits = 0
    clause_total = 0
    clause_hits = 0
    critical_total = 0
    critical_attributed = 0

    for gold in gold_records:
        doc_id = gold["doc_id"]
        gt = gold["ground_truth"]
        pred = predictions_by_doc_id.get(doc_id)
        if not pred:
            continue

        pred_title = (pred.get("identification", {}).get("title") or "").strip().lower()
        gt_title = (gt.get("title") or "").strip().lower()
        if pred_title == gt_title:
            title_hits += 1

        pred_dl = pred.get("dates", {}).get("submission_deadline", {})
        if pred_dl.get("value") == gt.get("submission_deadline"):
            deadline_hits += 1
        if pred_dl.get("value") is not None:
            critical_total += 1
            if isinstance(pred_dl.get("evidence_page"), int) and pred_dl["evidence_page"] >= 1:
                critical_attributed += 1

        for g_key, p_key in (("emd", "emd"), ("estimated_value", "estimated_value")):
            if g_key in gt:
                financial_total += 1
                pf = pred.get("financial", {}).get(p_key, {})
                if pf.get("value") == gt[g_key]:
                    financial_hits += 1
                if pf.get("value") is not None:
                    critical_total += 1
                    if isinstance(pf.get("evidence_page"), int) and pf["evidence_page"] >= 1:
                        critical_attributed += 1

        gt_certs = {c.upper() for c in gt.get("mandatory_certifications", [])}
        pred_certs = {
            c.get("cert_type", "").upper()
            for c in pred.get("eligibility", {}).get("certifications", [])
            if c.get("is_mandatory")
        }
        clause_total += len(gt_certs)
        clause_hits += len(gt_certs & pred_certs)

    n = len(gold_records)
    metrics = {
        "title_accuracy": round(title_hits / n, 4),
        "deadline_accuracy": round(deadline_hits / n, 4),
        "financial_accuracy": round(financial_hits / financial_total, 4) if financial_total else 0.0,
        "mandatory_clause_recall": round(clause_hits / clause_total, 4) if clause_total else 1.0,
        "critical_source_page_attribution": (
            round(critical_attributed / critical_total, 4) if critical_total else 0.0
        ),
        "duplicate_detection_precision": round(duplicate_detection_precision, 4),
        "alert_delivery_success": round(alert_delivery_success, 4),
    }
    passed = {k: metrics[k] >= threshold for k, threshold in LAUNCH_GATES.items()}
    return EvaluationReport(
        sample_count=n,
        metrics=metrics,
        passed_gates=passed,
        all_passed=all(passed.values()),
    )
