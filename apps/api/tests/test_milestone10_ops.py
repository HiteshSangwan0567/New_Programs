"""Unit tests for Milestone 10 worker CLI and production preflight validator."""

from __future__ import annotations

import json
from pathlib import Path

from scripts.preflight_check import check_env, check_optional_providers
from workers.cli import main as worker_cli_main


def test_preflight_check_rejects_insecure_prod_config() -> None:
    errors = check_env(
        {
            "APP_ENV": "development",
            "DATABASE_URL": "",
            "SUPABASE_JWT_SECRET": "short",
            "ENABLE_DEMO_DATA": "true",
            "CORS_ORIGINS": "*",
            "CPPP_CONNECTOR_ENABLED": "true",
        }
    )
    assert any("APP_ENV" in e for e in errors)
    assert any("DATABASE_URL" in e for e in errors)
    assert any("32 characters" in e for e in errors)
    assert any("ENABLE_DEMO_DATA" in e for e in errors)
    assert any("CORS_ORIGINS" in e for e in errors)
    assert any("PORTAL_TERMS_REVIEWED" in e for e in errors)


def test_preflight_check_accepts_hardened_prod_config() -> None:
    errors = check_env(
        {
            "APP_ENV": "production",
            "DATABASE_URL": "postgresql://user:pass@db.internal:5432/bidsutra",
            "SUPABASE_JWT_SECRET": "x" * 40,
            "ENABLE_DEMO_DATA": "false",
            "CORS_ORIGINS": "https://app.bidsutra.in",
        }
    )
    assert errors == []
    warnings = check_optional_providers({})
    assert len(warnings) == 4


def test_worker_cli_diff_and_digest_preview(tmp_path: Path, capsys) -> None:
    old_file = tmp_path / "old.json"
    new_file = tmp_path / "new.json"
    old_file.write_text(json.dumps({"submission_deadline_at": "2027-01-10T17:00:00Z", "emd_amount": 500000}), encoding="utf-8")
    new_file.write_text(json.dumps({"submission_deadline_at": "2027-01-17T17:00:00Z", "emd_amount": 300000}), encoding="utf-8")

    rc = worker_cli_main(["diff-snapshots", "--old", str(old_file), "--new", str(new_file)])
    assert rc == 0
    diff_out = json.loads(capsys.readouterr().out)
    assert diff_out["diff_count"] == 2

    rc_digest = worker_cli_main(["preview-digest", "--format", "json"])
    assert rc_digest == 0
    digest_out = json.loads(capsys.readouterr().out)
    assert "subject" in digest_out and "html_body" in digest_out
