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
from apps.api.services.postgres_ops import PostgresOpsMixin


def _iso(val: Any) -> str | None:
    if val is None:
        return None
    if hasattr(val, "isoformat"):
        return val.isoformat()
    return str(val)


def _float_or_none(val: Any) -> float | None:
    return float(val) if val is not None else None


class PostgresRepository(PostgresOpsMixin):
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
        exclude: str | None = None,
        sector: str | None = None,
        region_code: str | None = None,
        procurement_type: str | None = None,
        source_code: str | None = None,
        ref_no: str | None = None,
        min_value: float | None = None,
        max_value: float | None = None,
        tender_status: str | None = None,
        include_demo: bool = True,
        deadline_days: int | None = None,
        sort: str = "deadline_asc",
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
        if procurement_type:
            clauses.append("lower(t.procurement_type) = lower(%s)")
            params.append(procurement_type)
        if source_code:
            clauses.append("lower(ds.code) = lower(%s)")
            params.append(source_code)
        if ref_no:
            clauses.append("t.reference_no ILIKE %s")
            params.append(f"%{ref_no}%")
        if tender_status:
            clauses.append("lower(t.status) = lower(%s)")
            params.append(tender_status)
        if min_value is not None:
            clauses.append("t.estimated_value >= %s")
            params.append(min_value)
        if max_value is not None:
            clauses.append("t.estimated_value <= %s")
            params.append(max_value)
        if deadline_days is not None:
            now = datetime.now(UTC)
            clauses.append("t.submission_deadline_at BETWEEN %s AND %s")
            params.extend([now, now + timedelta(days=deadline_days)])
        if q:
            clauses.append("t.search_vector @@ websearch_to_tsquery('english', %s)")
            params.append(q)
        if exclude:
            for term in exclude.replace(",", " ").split():
                if term:
                    clauses.append(
                        "NOT (coalesce(t.title, '') || ' ' || coalesce(t.description, '')) ILIKE %s"
                    )
                    params.append(f"%{term}%")

        order_map = {
            "value_desc": "t.estimated_value DESC NULLS LAST",
            "published_desc": "t.published_at DESC NULLS LAST",
            "deadline_asc": "t.submission_deadline_at ASC NULLS LAST",
        }
        order_sql = order_map.get(sort, "t.submission_deadline_at ASC NULLS LAST")
        where_sql = " AND ".join(clauses)
        offset = (page - 1) * page_size

        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT count(*)::int AS total
                FROM public.tenders t
                JOIN public.data_sources ds ON ds.id = t.primary_source_id
                WHERE {where_sql}
                """,
                params,
            )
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
                ORDER BY {order_sql}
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

    def get_user(self, user_id: str) -> dict[str, Any] | None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT id::text, email, full_name, is_platform_admin, created_at
                FROM public.users WHERE id = %s
                """,
                (user_id,),
            )
            row = cur.fetchone()
            if row:
                row["created_at"] = _iso(row["created_at"])
            return row

    def get_user_memberships(self, user_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn, conn.cursor() as cur:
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
            return list(cur.fetchall())

    def get_plan_for_org(self, organisation_id: str) -> dict[str, Any]:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT p.code, p.name, p.currency_code, p.monthly_price, p.annual_price, p.entitlements
                FROM public.subscriptions s
                JOIN public.plans p ON p.code = s.plan_code
                WHERE s.organisation_id = %s
                ORDER BY s.created_at DESC
                LIMIT 1
                """,
                (organisation_id,),
            )
            row = cur.fetchone()
            if not row:
                cur.execute(
                    "SELECT code, name, currency_code, monthly_price, annual_price, entitlements FROM public.plans WHERE code = 'free'"
                )
                row = cur.fetchone()
            assert row is not None
            return {
                **row,
                "monthly_price": float(row["monthly_price"]),
                "annual_price": float(row["annual_price"]),
            }

    def list_plans(self) -> list[dict[str, Any]]:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT code, name, currency_code, monthly_price, annual_price, entitlements
                FROM public.plans
                WHERE is_active = true
                ORDER BY monthly_price ASC
                """
            )
            return [
                {
                    **row,
                    "monthly_price": float(row["monthly_price"]),
                    "annual_price": float(row["annual_price"]),
                    "recommended": row["code"] == "professional",
                }
                for row in cur.fetchall()
            ]

    def get_company(self, company_id: str, organisation_id: str) -> dict[str, Any] | None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT id::text, organisation_id::text, legal_name, primary_sector, sectors,
                       country_code, state_code, currency_code, annual_turnover, avg_turnover_3y,
                       consultancy_turnover, net_worth, years_experience, employee_count,
                       govt_project_count, has_gst, has_pan, is_blacklisted, branch_states, is_demo
                FROM public.company_profiles
                WHERE id = %s AND organisation_id = %s
                """,
                (company_id, organisation_id),
            )
            row = cur.fetchone()
            if not row:
                return None
            return {
                **row,
                "annual_turnover": _float_or_none(row["annual_turnover"]),
                "avg_turnover_3y": _float_or_none(row["avg_turnover_3y"]),
                "consultancy_turnover": _float_or_none(row["consultancy_turnover"]),
                "net_worth": _float_or_none(row["net_worth"]),
                "years_experience": _float_or_none(row["years_experience"]),
            }

    def get_tender_detail(self, tender_id: str, *, include_requirements: bool) -> dict[str, Any] | None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT t.id::text, t.title, t.reference_no, coalesce(b.name, 'Unknown Buyer') AS buyer_name,
                       ds.code AS source_code, t.official_url, t.description, t.sector, t.procurement_type,
                       t.country_code, t.region_code, t.currency_code, t.estimated_value,
                       t.emd_amount, t.tender_fee, t.published_at, t.pre_bid_at,
                       t.submission_deadline_at, t.status, t.quality_score, t.verification_status,
                       t.last_verified_at, t.is_demo
                FROM public.tenders t
                JOIN public.data_sources ds ON ds.id = t.primary_source_id
                LEFT JOIN public.buyers b ON b.id = t.buyer_id
                WHERE t.id = %s AND t.status <> 'draft'
                """,
                (tender_id,),
            )
            row = cur.fetchone()
            if not row:
                return None

            cur.execute(
                "SELECT count(*)::int AS cnt FROM public.tender_requirements WHERE tender_id = %s",
                (tender_id,),
            )
            req_count_row = cur.fetchone()
            req_count = req_count_row["cnt"] if req_count_row else 0

            reqs: list[dict[str, Any]] = []
            events: list[dict[str, Any]] = []
            if include_requirements:
                cur.execute(
                    """
                    SELECT id::text, taxonomy_code, title, clause_ref, source_page AS evidence_page,
                           verbatim_text, operator, expected_numeric, expected_unit, expected_text,
                           is_mandatory, needs_review
                    FROM public.tender_requirements WHERE tender_id = %s
                    """,
                    (tender_id,),
                )
                for r in cur.fetchall():
                    reqs.append({**r, "expected_numeric": _float_or_none(r["expected_numeric"])})

                cur.execute(
                    """
                    SELECT id::text, event_type, field_name, old_value, new_value, source_page,
                           summary, detected_at
                    FROM public.tender_events WHERE tender_id = %s ORDER BY detected_at DESC
                    """,
                    (tender_id,),
                )
                for ev in cur.fetchall():
                    events.append({**ev, "detected_at": _iso(ev["detected_at"])})

            return {
                **row,
                "estimated_value": _float_or_none(row["estimated_value"]),
                "emd_amount": _float_or_none(row["emd_amount"]),
                "tender_fee": _float_or_none(row["tender_fee"]),
                "published_at": _iso(row["published_at"]),
                "pre_bid_at": _iso(row["pre_bid_at"]),
                "submission_deadline_at": _iso(row["submission_deadline_at"]),
                "last_verified_at": _iso(row["last_verified_at"]),
                "amendment_count": len(events),
                "requirements_gated": not include_requirements,
                "requirements_count": req_count,
                "requirements": reqs,
                "events": events,
                "disclaimer": (
                    "BidSutra is an independent private information service. Official tender "
                    "documents prevail over extracted summaries."
                ),
            }

    def save_assessment(
        self,
        *,
        organisation_id: str,
        company_id: str,
        tender_id: str,
        result: dict[str, Any],
        is_demo: bool = False,
    ) -> str:
        assessment_id = str(uuid.uuid4())
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT coalesce(max(assessment_version), 0) + 1 AS next_ver
                FROM public.eligibility_assessments
                WHERE tender_id = %s AND company_id = %s
                """,
                (tender_id, company_id),
            )
            ver_row = cur.fetchone()
            next_ver = ver_row["next_ver"] if ver_row else 1

            cur.execute(
                """
                INSERT INTO public.eligibility_assessments (
                    id, organisation_id, company_id, tender_id, assessment_version, engine_version,
                    decision, weighted_score, coverage_percent, dimension_scores,
                    mandatory_failures_count, unknown_count, review_count, recommendation_text, is_demo
                ) VALUES (
                    %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s::jsonb,
                    %s, %s, %s, %s, %s
                )
                """,
                (
                    assessment_id,
                    organisation_id,
                    company_id,
                    tender_id,
                    next_ver,
                    result["engine_version"],
                    result["decision"],
                    result["weighted_score"],
                    result["coverage_percent"],
                    json.dumps(result["dimension_scores"]),
                    result["mandatory_failures_count"],
                    result["unknown_count"],
                    result["review_count"],
                    result["recommendation_text"],
                    is_demo,
                ),
            )
            for r in result.get("results", []):
                cur.execute(
                    """
                    INSERT INTO public.eligibility_evidence (
                        organisation_id, assessment_id, requirement_id, status, rationale
                    ) VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (assessment_id, requirement_id) DO NOTHING
                    """,
                    (organisation_id, assessment_id, r["requirement_id"], r["status"], r["rationale"]),
                )
            conn.commit()
            return assessment_id

    def list_saved_tenders(self, organisation_id: str, stage: str | None = None) -> list[dict[str, Any]]:
        params: list[Any] = [organisation_id]
        stage_sql = ""
        if stage:
            stage_sql = "AND s.stage = %s"
            params.append(stage)
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT s.id::text, s.organisation_id::text, s.company_id::text, s.tender_id::text,
                       t.title AS tender_title, t.submission_deadline_at, s.stage,
                       s.assigned_to::text, s.notes, s.created_at
                FROM public.saved_tenders s
                JOIN public.tenders t ON t.id = s.tender_id
                WHERE s.organisation_id = %s {stage_sql}
                ORDER BY s.created_at DESC
                """,
                params,
            )
            return [
                {
                    **row,
                    "submission_deadline_at": _iso(row["submission_deadline_at"]),
                    "created_at": _iso(row["created_at"]),
                }
                for row in cur.fetchall()
            ]

    def process_razorpay_webhook(
        self,
        *,
        event_id: str,
        event_type: str,
        payload: dict[str, Any],
    ) -> str:
        """Atomically record verified Razorpay webhook and reconcile subscription state."""
        sub_entity = payload.get("payload", {}).get("subscription", {}).get("entity", {})
        notes = sub_entity.get("notes", {}) if isinstance(sub_entity, dict) else {}
        org_id = notes.get("organisation_id")
        plan_code = notes.get("plan_code")

        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.billing_webhook_events (
                    provider, provider_event_id, event_type, signature_verified, payload, processed_at
                ) VALUES ('razorpay', %s, %s, true, %s::jsonb, now())
                ON CONFLICT (provider_event_id) DO NOTHING
                RETURNING id
                """,
                (event_id, event_type, json.dumps(payload)),
            )
            if cur.fetchone() is None:
                conn.commit()
                return "duplicate_ignored"

            if org_id and event_type in {"subscription.activated", "subscription.charged"}:
                cur.execute("SELECT 1 FROM public.organisations WHERE id = %s", (org_id,))
                if cur.fetchone() and plan_code:
                    cur.execute("SELECT 1 FROM public.plans WHERE code = %s", (plan_code,))
                    if cur.fetchone():
                        cur.execute(
                            """
                            UPDATE public.subscriptions
                            SET plan_code = %s, status = 'active', razorpay_subscription_id = %s
                            WHERE organisation_id = %s
                            """,
                            (plan_code, sub_entity.get("id"), org_id),
                        )
                        cur.execute(
                            """
                            INSERT INTO public.audit_logs (organisation_id, action, resource_type, metadata)
                            VALUES (%s, %s, 'subscription', %s::jsonb)
                            """,
                            (org_id, f"billing.webhook.{event_type}", json.dumps({"event_id": event_id})),
                        )
            conn.commit()
            return "processed"


_PG_REPO_CACHE: dict[str, PostgresRepository] = {}


def get_postgres_repo(database_url: str) -> PostgresRepository | None:
    """Return cached PostgresRepository when DATABASE_URL is configured, else None."""
    if not database_url:
        return None
    repo = _PG_REPO_CACHE.get(database_url)
    if repo is None:
        repo = PostgresRepository(database_url)
        _PG_REPO_CACHE[database_url] = repo
    return repo
