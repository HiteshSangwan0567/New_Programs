"""Validate BidSutra Milestone 1 specifications, schemas, taxonomy, and SQL snapshot."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

REQUIRED_DOCS = [
    "01_PRODUCT_REQUIREMENTS.md",
    "02_SYSTEM_ARCHITECTURE.md",
    "03_DATABASE_SCHEMA.md",
    "04_DATA_SOURCE_REGISTER.md",
    "05_AI_EXTRACTION_SPEC.md",
    "06_ELIGIBILITY_ENGINE.md",
    "07_API_SPECIFICATION.md",
    "08_SECURITY_REQUIREMENTS.md",
    "09_TESTING_STRATEGY.md",
    "10_DEPLOYMENT_GUIDE.md",
    "11_PRODUCT_ROADMAP.md",
]


def check_docs() -> list[str]:
    errors: list[str] = []
    docs_dir = ROOT / "docs"
    for name in REQUIRED_DOCS:
        p = docs_dir / name
        if not p.is_file() or p.stat().st_size < 500:
            errors.append(f"Missing or incomplete doc: docs/{name}")

    api_doc = (docs_dir / "07_API_SPECIFICATION.md").read_text(encoding="utf-8")
    endpoint_rows = re.findall(
        r"^\|\s*\d+\s*\|\s*`(GET|POST|PATCH|PUT|DELETE)`\s*\|", api_doc, re.MULTILINE
    )
    if not (40 <= len(endpoint_rows) <= 50):
        errors.append(f"Expected 40-50 API endpoints in 07_API_SPECIFICATION.md, found {len(endpoint_rows)}")
    else:
        print(f"OK  docs: {len(REQUIRED_DOCS)} specs present, {len(endpoint_rows)} API endpoints documented")
    return errors


def check_json_and_taxonomy() -> list[str]:
    errors: list[str] = []
    schema_path = ROOT / "ai" / "extraction" / "schema.json"
    sample_path = ROOT / "ai" / "extraction" / "sample_extraction_demo.json"
    taxonomy_path = ROOT / "ai" / "matching" / "taxonomy.json"
    gold_path = ROOT / "ai" / "evaluation" / "gold_schema.json"

    for path in (schema_path, sample_path, taxonomy_path, gold_path):
        try:
            json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"Invalid JSON in {path.relative_to(ROOT)}: {exc}")

    if errors:
        return errors

    taxonomy = json.loads(taxonomy_path.read_text(encoding="utf-8"))
    total_weight = sum(taxonomy["dimension_weights"].values())
    if total_weight != 100:
        errors.append(f"taxonomy dimension_weights sum to {total_weight}, expected 100")

    valid_codes = {c["code"] for c in taxonomy["codes"]}
    sample = json.loads(sample_path.read_text(encoding="utf-8"))
    if sample.get("is_demo") is not True:
        errors.append("sample_extraction_demo.json must have is_demo=true")
    for req in sample.get("requirements", []):
        if req["taxonomy_code"] not in valid_codes:
            errors.append(f"Unknown taxonomy_code in sample: {req['taxonomy_code']}")

    # Ensure every seeded taxonomy code in 001_seed matches taxonomy.json.
    seed_sql = (ROOT / "database" / "seed" / "001_seed_plans_and_sources.sql").read_text(encoding="utf-8")
    sql_codes = set(re.findall(r"\('([a-z]+\.[a-z0-9_]+)',\s*'[a-z_]+',", seed_sql))
    if sql_codes != valid_codes:
        errors.append(
            f"Taxonomy mismatch between JSON ({len(valid_codes)}) and SQL seed ({len(sql_codes)}): "
            f"missing_in_sql={sorted(valid_codes - sql_codes)} extra_in_sql={sorted(sql_codes - valid_codes)}"
        )

    if not errors:
        print(f"OK  ai: JSON schemas valid, taxonomy synced ({len(valid_codes)} codes, weights=100)")
    return errors


def check_sql_snapshot() -> list[str]:
    errors: list[str] = []
    m1 = (ROOT / "database" / "migrations" / "0001_initial_schema.sql").read_text(encoding="utf-8")
    m2 = (ROOT / "database" / "migrations" / "0002_rls_policies.sql").read_text(encoding="utf-8")
    snap = (ROOT / "database" / "schema.sql").read_text(encoding="utf-8")

    if m1.strip() not in snap or m2.strip() not in snap:
        errors.append("database/schema.sql is out of sync with migrations/0001 + 0002")

    tables_created = set(re.findall(r"CREATE TABLE public\.([a-z_]+)\s*\(", m1))
    tables_rls = set(re.findall(r"ALTER TABLE public\.([a-z_]+) ENABLE ROW LEVEL SECURITY;", m2))
    missing_rls = sorted(tables_created - tables_rls)
    if missing_rls:
        errors.append(f"Tables missing ENABLE ROW LEVEL SECURITY: {missing_rls}")

    if not errors:
        print(f"OK  sql: schema.sql in sync, {len(tables_created)}/{len(tables_created)} tables have RLS enabled")
    return errors


def check_seed_safety() -> list[str]:
    errors: list[str] = []
    prod_seed = (ROOT / "database" / "seed" / "001_seed_plans_and_sources.sql").read_text(encoding="utf-8")
    if "is_enabled" in prod_seed and re.search(r",\s*'pending_review',\s*true\)", prod_seed):
        errors.append("Production seed enables a data source whose compliance_status is pending_review")
    if "is_demo" in prod_seed:
        errors.append("Production seed 001 should not contain demo records")
    if not errors:
        print("OK  seeds: production reference seed has all pending_review sources disabled and zero demo data")
    return errors


def main() -> int:
    all_errors: list[str] = []
    all_errors.extend(check_docs())
    all_errors.extend(check_json_and_taxonomy())
    all_errors.extend(check_sql_snapshot())
    all_errors.extend(check_seed_safety())

    if all_errors:
        print("\nVALIDATION FAILED:")
        for err in all_errors:
            print(f"  - {err}")
        return 1

    print("\nAll BidSutra Milestone 1 spec checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
