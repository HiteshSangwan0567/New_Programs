"""Unified CLI entrypoint for BidSutra background workers.

Supports safe local execution and scheduled job runners (cron / Cloud Scheduler / GitHub Actions).
Never bypasses portal terms review or fabricates live LLM / email credentials.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any

from ai.evaluation.harness import evaluate_predictions
from apps.api.services.store import get_store
from workers.amendments.diff import diff_tender_versions
from workers.notifications.digest import build_daily_digest


def _cmd_eval_gold(args: argparse.Namespace) -> int:
    gold_path = Path(args.gold)
    pred_path = Path(args.predictions)
    if not gold_path.is_file() or not pred_path.is_file():
        print(f"Missing input file(s): {gold_path}, {pred_path}", file=sys.stderr)
        return 2
    gold_records: list[dict[str, Any]] = json.loads(gold_path.read_text(encoding="utf-8"))
    preds_by_id: dict[str, dict[str, Any]] = json.loads(pred_path.read_text(encoding="utf-8"))
    report = evaluate_predictions(
        gold_records,
        preds_by_id,
        duplicate_detection_precision=args.dedup_precision,
        alert_delivery_success=args.alert_success,
    )
    print(json.dumps(asdict(report), indent=2))
    return 0 if report.all_passed else 1


def _cmd_diff_snapshots(args: argparse.Namespace) -> int:
    old_snap: dict[str, Any] = json.loads(Path(args.old).read_text(encoding="utf-8"))
    new_snap: dict[str, Any] = json.loads(Path(args.new).read_text(encoding="utf-8"))
    events = diff_tender_versions(old_snap, new_snap)
    print(json.dumps({"diff_count": len(events), "events": events}, indent=2, default=str))
    return 0


def _cmd_preview_digest(args: argparse.Namespace) -> int:
    store = get_store()
    payload = build_daily_digest(
        store,
        user_id=args.user_id,
        organisation_id=args.organisation_id,
        recipient_email=args.email,
    )
    if args.format == "html":
        print(payload.html_body)
    else:
        print(json.dumps(asdict(payload), indent=2, default=str))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="bidsutra-workers", description="BidSutra background job CLI.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_eval = sub.add_parser("eval-gold", help="Score AI extraction predictions against a gold JSON dataset.")
    p_eval.add_argument("--gold", required=True, help="Path to gold-standard JSON array.")
    p_eval.add_argument("--predictions", required=True, help="Path to predictions map keyed by doc_id.")
    p_eval.add_argument("--dedup-precision", type=float, default=0.0)
    p_eval.add_argument("--alert-success", type=float, default=0.0)
    p_eval.set_defaults(func=_cmd_eval_gold)

    p_diff = sub.add_parser("diff-snapshots", help="Diff two normalised tender JSON snapshots for amendments.")
    p_diff.add_argument("--old", required=True, help="Path to previous tender snapshot JSON.")
    p_diff.add_argument("--new", required=True, help="Path to updated tender snapshot JSON.")
    p_diff.set_defaults(func=_cmd_diff_snapshots)

    p_digest = sub.add_parser("preview-digest", help="Render a demo daily email digest without sending via Resend.")
    p_digest.add_argument("--user-id", default="00000000-0000-4000-8000-000000000001")
    p_digest.add_argument("--organisation-id", default="00000000-0000-4000-8000-000000000002")
    p_digest.add_argument("--email", default="founder@example.in")
    p_digest.add_argument("--format", choices=["json", "html"], default="json")
    p_digest.set_defaults(func=_cmd_preview_digest)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
