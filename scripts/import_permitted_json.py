"""CLI to validate and dry-run import a permitted tender JSON export (no scraping).

Usage:
    python3 scripts/import_permitted_json.py --file path/to/export.json --source cppp
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from apps.api.services.store import AppStore
from connectors.common.fixture_adapter import FixtureConnector
from workers.ingestion.pipeline import run_ingestion


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate a permitted tender JSON export via ingestion pipeline.")
    parser.add_argument("--file", type=Path, required=True, help="Path to JSON array export")
    parser.add_argument("--source", choices=["cppp", "maharashtra"], required=True)
    parser.add_argument("--approve-manual", action="store_true", help="Confirm records are legally permitted for import")
    args = parser.parse_args()

    if not args.file.is_file():
        print(f"File not found: {args.file}", file=sys.stderr)
        return 1

    official_url = (
        "https://eprocure.gov.in" if args.source == "cppp" else "https://mahatenders.gov.in"
    )
    store = AppStore(load_demo_data=False)
    if args.approve_manual:
        store.data_sources[args.source]["compliance_status"] = "approved"
        store.data_sources[args.source]["is_enabled"] = True

    connector = FixtureConnector.from_json_file(
        args.file,
        source_code=args.source,
        official_url=official_url,
        compliance_approved=args.approve_manual,
    )
    result = run_ingestion(
        store,
        connector,
        source_authenticity="manual_upload",
        is_demo=False,
    )
    print(json.dumps(result, indent=2))
    return 0 if result["status"] in {"succeeded", "skipped_disabled"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
