"""Live PostgreSQL 15+/16 repository adapter using psycopg v3 (Milestone 7).

All queries are strictly parameterized and tenant-scoped by organisation_id.
Uses real PostgreSQL tsvector Full-Text Search (search_vector) and database-level
unique constraints for webhook replay idempotency.
"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
from psycopg.rows import dict_row

from apps.api.schemas.common import MemberRole
from apps.api.schemas.eligibility import (
    CompanyCertification,
    CompanyProject,
    CompanySnapshot,
    TenderRequirementInput,
    TenderSnapshot,
)


def _iso(val: Any) -> str | None:
    if val is None:
        return None
    if hasattr(val, "isoformat"):
        return val.isoformat()
    return str(val)


def _float_or_none(val: Any) -> float | None:
    return float(val) if val is not None else None


class PostgresRepository:
    """Parameterized psycopg v3 repository mirroring BidSutra's AppStore contracts."""

    def __init__(self, database_url: str) -> None:
        self.database_url = database_url

    def _connect(self) -> psycopg.Connection[dict[str, Any]]:
        return psycopg.connect(self.database_url, row_factory=dict_row)

    def ping(self) -> dict[str, Any]:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute("SELECT 1 AS ok, count(*)::int AS table_count FROM information_schema.tables WHERE table_schema = 'public'")
            row = cur.fetchone()
            return {"ok": bool(row and row["ok"] == 1), "table_count": row["table_count"] if row else 0}

    def bootstrap_user_org(
        self,
        *,
        user_id: str,
        email: str,
        full_name: str,
        organisation_name: str | None = None,
        state_code: str | None = None,
    ) -> dict[str, Any]:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.users (id, email, full_name)
                VALUES (%s, %s, %s)
                ON CONFLICT (id) DO UPDATE
                SET full_name = EXCLUDED.full_name, email = EXCLUDED.email
                RETURNING id::text, email, full_name, is_platform_admin, created_at
                """,
                (user_id, email, full_name),
            )
            user_row = cur.fetchone()
            assert user_row is not None

            cur.execute(
                """
                SELECT m.organisation_id::text, o.name AS organisation_name, m.role
                FROM public.organisation_members m
                JOIN public.organisations o ON o.id = m.organisation_id
                WHERE m.user_id = %s
                ORDER BY m.created_at ASC
                """,
                (user_id,),
            )
            memberships = list(cur.fetchall())

            if not memberships:
                org_id = str(uuid.uuid4())
                org_name = organisation_name or f"{full_name}'s Organisation"
                cur.execute(
                    """
                    INSERT INTO public.organisations (id, name, state_code, billing_email)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (org_id, org_name, state_code, email),
                )
                cur.execute(
                    """
                    INSERT INTO public.organisation_members (organisation_id, user_id, role)
                    VALUES (%s, %s, %s)
                    """,
                    (org_id, user_id, str(MemberRole.OWNER)),
                )
                cur.execute(
                    """
                    INSERT INTO public.subscriptions (organisation_id, plan_code, billing_cycle, status)
                    VALUES (%s, 'free', 'monthly', 'active')
                    """,
                    (org_id,),
                )
                cur.execute(
                    """
                    INSERT INTO public.audit_logs (organisation_id, actor_user_id, action, resource_type, resource_id)
                    VALUES (%s, %s, 'org.bootstrapped', 'organisation', %s)
                    """,
                    (org_id, user_id, org_id),
                )
                memberships = [
                    {
                        "organisation_id": org_id,
                        "organisation_name": org_name,
                        "role": str(MemberRole.OWNER),
                    }
                ]
            conn.commit()
            user_row["created_at"] = _iso(user_row["created_at"])
            return {"user": user_row, "memberships": memberships}

    def create_company(
        self,
        *,
        organisation_id: str,
        actor_user_id: str,
        data: dict[str, Any],
    ) -> dict[str, Any]:
        comp_id = str(uuid.uuid4())
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.company_profiles (
                    id, organisation_id, legal_name, primary_sector, sectors, country_code,
                    state_code, currency_code, annual_turnover, avg_turnover_3y,
                    consultancy_turnover, net_worth, years_experience, employee_count,
                    govt_project_count, has_gst, has_pan, is_blacklisted, branch_states
                ) VALUES (
                    %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s,
                    %s, %s, %s, %s,
                    %s, %s, %s, %s, %s
                )
                RETURNING id::text, organisation_id::text, legal_name, primary_sector, sectors,
                          country_code, state_code, currency_code, annual_turnover, avg_turnover_3y,
                          consultancy_turnover, net_worth, years_experience, employee_count,
                          govt_project_count, has_gst, has_pan, is_blacklisted, branch_states
                """,
                (
                    comp_id,
                    organisation_id,
                    data["legal_name"],
                    data["primary_sector"],
                    data.get("sectors", []),
                    data.get("country_code", "IN").upper(),
                    data.get("state_code"),
                    data.get("currency_code", "INR").upper(),
                    data.get("annual_turnover"),
                    data.get("avg_turnover_3y"),
                    data.get("consultancy_turnover"),
                    data.get("net_worth"),
                    data.get("years_experience"),
                    data.get("employee_count"),
                    data.get("govt_project_count", 0),
                    data.get("has_gst"),
                    data.get("has_pan"),
                    data.get("is_blacklisted", False),
                    data.get("branch_states", []),
                ),
            )
            row = cur.fetchone()
            assert row is not None
            cur.execute(
                """
                INSERT INTO public.audit_logs (organisation_id, actor_user_id, action, resource_type, resource_id)
                VALUES (%s, %s, 'company.created', 'company_profile', %s)
                """,
                (organisation_id, actor_user_id, comp_id),
            )
            conn.commit()
            return row

    def list_companies(self, organisation_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT id::text, organisation_id::text, legal_name, primary_sector, state_code,
                       currency_code, annual_turnover, avg_turnover_3y, consultancy_turnover
                FROM public.company_profiles
                WHERE organisation_id = %s
                ORDER BY created_at DESC
                """,
                (organisation_id,),
            )
            return list(cur.fetchall())

    def build_company_snapshot(self, company_id: str, organisation_id: str) -> CompanySnapshot | None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT * FROM public.company_profiles
                WHERE id = %s AND organisation_id = %s
                """,
                (company_id, organisation_id),
            )
            row = cur.fetchone()
            if not row:
                return None

            cur.execute(
                """
                SELECT project_name, sector, is_government, contract_value, completion_date, status
                FROM public.company_experience
                WHERE company_id = %s AND organisation_id = %s
                """,
                (company_id, organisation_id),
            )
            projects = [
                CompanyProject(
                    project_name=e["project_name"],
                    sector=e["sector"],
                    is_government=e["is_government"],
                    contract_value=_float_or_none(e["contract_value"]),
                    completion_date=e["completion_date"],
                    status=e["status"],
                )
                for e in cur.fetchall()
            ]

            cur.execute(
                """
                SELECT cert_type, expiry_date, verified_status
                FROM public.company_certifications
                WHERE company_id = %s AND organisation_id = %s
                """,
                (company_id, organisation_id),
            )
            certs = [
                CompanyCertification(
                    cert_type=c["cert_type"],
                    expiry_date=c["expiry_date"],
                    verified=(c["verified_status"] == "verified"),
                )
                for c in cur.fetchall()
            ]

            return CompanySnapshot(
                company_id=str(row["id"]),
                legal_name=row["legal_name"],
                primary_sector=row["primary_sector"],
                sectors=list(row["sectors"] or []),
                state_code=row["state_code"],
                branch_states=list(row["branch_states"] or []),
                currency_code=row["currency_code"],
                annual_turnover=_float_or_none(row["annual_turnover"]),
                avg_turnover_3y=_float_or_none(row["avg_turnover_3y"]),
                consultancy_turnover=_float_or_none(row["consultancy_turnover"]),
                net_worth=_float_or_none(row["net_worth"]),
                years_experience=_float_or_none(row["years_experience"]),
                employee_count=row["employee_count"],
                govt_project_count=row["govt_project_count"],
                has_gst=row["has_gst"],
                has_pan=row["has_pan"],
                is_blacklisted=row["is_blacklisted"],
                certifications=certs,
                projects=projects,
            )

    def search_tenders(
        self,
        *,
        q: str | None = None,
        sector: str | None = None,
        region_code: str | None = None,
        include_demo: bool = True,
        deadline_days: int | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict[str, Any]:
        clauses = ["t.status <> 'draft'"]
        params: list[Any] = []

        if not include_demo:
            clauses.append("t.is_demo = false")
        if sector:
            clauses.append("lower(t.sector) = lower(%s)")
            params.append(sector)
        if region_code:
            clauses.append("lower(t.region_code) = lower(%s)")
            params.append(region_code)
        if deadline_days is not None:
            now = datetime.now(UTC)
            clauses.append("t.submission_deadline_at BETWEEN %s AND %s")
            params.extend([now, now + timedelta(days=deadline_days)])
        if q:
            clauses.append("t.search_vector @@ websearch_to_tsquery('english', %s)")
            params.append(q)

        where_sql = " AND ".join(clauses)
        offset = (page - 1) * page_size

        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(f"SELECT count(*)::int AS total FROM public.tenders t WHERE {where_sql}", params)
            count_row = cur.fetchone()
            total = count_row["total"] if count_row else 0

            cur.execute(
                f"""
                SELECT t.id::text, t.title, t.reference_no, coalesce(b.name, 'Unknown Buyer') AS buyer_name,
                       ds.code AS source_code, t.official_url, t.sector, t.procurement_type,
                       t.country_code, t.region_code, t.currency_code, t.estimated_value,
                       t.emd_amount, t.tender_fee, t.published_at, t.submission_deadline_at,
                       t.status, t.quality_score, t.verification_status, t.last_verified_at, t.is_demo
                FROM public.tenders t
                JOIN public.data_sources ds ON ds.id = t.primary_source_id
                LEFT JOIN public.buyers b ON b.id = t.buyer_id
                WHERE {where_sql}
                ORDER BY t.submission_deadline_at ASC NULLS LAST
                LIMIT %s OFFSET %s
                """,
                [*params, page_size, offset],
            )
            items = []
            for row in cur.fetchall():
                items.append(
                    {
                        **row,
                        "estimated_value": _float_or_none(row["estimated_value"]),
                        "emd_amount": _float_or_none(row["emd_amount"]),
                        "tender_fee": _float_or_none(row["tender_fee"]),
                        "published_at": _iso(row["published_at"]),
                        "submission_deadline_at": _iso(row["submission_deadline_at"]),
                        "last_verified_at": _iso(row["last_verified_at"]),
                    }
                )
            return {"items": items, "total": total, "page": page, "page_size": page_size}

    def build_tender_snapshot(self, tender_id: str) -> TenderSnapshot | None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT id::text, title, sector, region_code, currency_code, submission_deadline_at
                FROM public.tenders WHERE id = %s
                """,
                (tender_id,),
            )
            row = cur.fetchone()
            if not row:
                return None

            cur.execute(
                """
                SELECT id::text, taxonomy_code, title, is_mandatory, operator, expected_numeric,
                       expected_unit, expected_text, metric_type, period_years, source_page,
                       clause_ref, needs_review
                FROM public.tender_requirements
                WHERE tender_id = %s
                """,
                (tender_id,),
            )
            reqs = [
                TenderRequirementInput(
                    requirement_id=r["id"],
                    taxonomy_code=r["taxonomy_code"] or "cmp.other",
                    title=r["title"],
                    is_mandatory=r["is_mandatory"],
                    operator=r["operator"],
                    expected_numeric=_float_or_none(r["expected_numeric"]),
                    expected_unit=r["expected_unit"],
                    expected_text=r["expected_text"],
                    metric_type=r["metric_type"],
                    period_years=r["period_years"],
                    evidence_page=r["source_page"],
                    clause_ref=r["clause_ref"],
                    needs_review=r["needs_review"],
                )
                for r in cur.fetchall()
            ]
            dl = row["submission_deadline_at"]
            return TenderSnapshot(
                tender_id=row["id"],
                title=row["title"],
                sector=row["sector"],
                region_code=row["region_code"],
                currency_code=row["currency_code"],
                submission_deadline_date=dl.date() if dl else None,
                requirements=reqs,
            )

    def save_tender_with_checklist(
        self,
        *,
        organisation_id: str,
        tender_id: str,
        company_id: str | None,
        saved_by: str,
    ) -> dict[str, Any]:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.saved_tenders (organisation_id, company_id, tender_id, saved_by, assigned_to)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (organisation_id, tender_id) DO UPDATE
                SET updated_at = now()
                RETURNING id::text, organisation_id::text, tender_id::text, stage
                """,
                (organisation_id, company_id, tender_id, saved_by, saved_by),
            )
            saved = cur.fetchone()
            assert saved is not None

            cur.execute(
                "SELECT count(*)::int AS cnt FROM public.bid_checklist_items WHERE saved_tender_id = %s",
                (saved["id"],),
            )
            cnt_row = cur.fetchone()
            if (cnt_row["cnt"] if cnt_row else 0) == 0:
                cur.execute(
                    """
                    INSERT INTO public.bid_checklist_items (
                        organisation_id, saved_tender_id, requirement_id, title, category
                    )
                    SELECT %s, %s, r.id, r.title, split_part(coalesce(r.taxonomy_code, 'compliance'), '.', 1)
                    FROM public.tender_requirements r
                    WHERE r.tender_id = %s
                    """,
                    (organisation_id, saved["id"], tender_id),
                )
            cur.execute(
                """
                SELECT id::text, title, category, status
                FROM public.bid_checklist_items
                WHERE saved_tender_id = %s AND organisation_id = %s
                """,
                (saved["id"], organisation_id),
            )
            items = list(cur.fetchall())
            conn.commit()
            return {**saved, "checklist_items": items}

    def record_webhook_event_idempotent(
        self,
        *,
        provider: str,
        provider_event_id: str,
        event_type: str,
        payload: dict[str, Any],
    ) -> bool:
        """Insert verified webhook event once; returns True if newly inserted, False on replay."""
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.billing_webhook_events (
                    provider, provider_event_id, event_type, signature_verified, payload, processed_at
                ) VALUES (%s, %s, %s, true, %s::jsonb, now())
                ON CONFLICT (provider_event_id) DO NOTHING
                RETURNING id
                """,
                (provider, provider_event_id, event_type, json.dumps(payload)),
            )
            inserted = cur.fetchone() is not None
            conn.commit()
            return inserted
