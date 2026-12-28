"""Secondary PostgreSQL operations mixin completing 48/48 live route persistence (Milestone 9)."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from typing import Any


def _iso(val: Any) -> str | None:
    if val is None:
        return None
    if hasattr(val, "isoformat"):
        return val.isoformat()
    return str(val)


def _num(val: Any) -> float | None:
    return float(val) if val is not None else None


class PostgresOpsMixin:
    """Mixed into PostgresRepository; expects self._connect()."""

    _connect: Any

    # ── Audit ─────────────────────────────────────────────────────────────────

    def log_audit(
        self,
        *,
        organisation_id: str | None,
        actor_user_id: str | None,
        action: str,
        resource_type: str,
        resource_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.audit_logs (
                    organisation_id, actor_user_id, action, resource_type, resource_id, metadata
                ) VALUES (%s, %s, %s, %s, %s, %s::jsonb)
                """,
                (
                    organisation_id,
                    actor_user_id,
                    action,
                    resource_type,
                    resource_id,
                    json.dumps(metadata or {}),
                ),
            )
            conn.commit()

    # ── Organisations & Members ───────────────────────────────────────────────

    def create_organisation(
        self,
        *,
        user_id: str,
        email: str | None,
        data: dict[str, Any],
    ) -> dict[str, Any]:
        org_id = str(uuid.uuid4())
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.users (id, email)
                VALUES (%s, %s)
                ON CONFLICT (id) DO NOTHING
                """,
                (user_id, email or f"{user_id}@unknown.local"),
            )
            cur.execute(
                """
                INSERT INTO public.organisations (id, name, gstin, pan, country_code, state_code, billing_email)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING id::text, name, gstin, pan, country_code, state_code, billing_email, status, is_demo, created_at
                """,
                (
                    org_id,
                    data["name"],
                    data.get("gstin"),
                    data.get("pan"),
                    data.get("country_code", "IN").upper(),
                    data.get("state_code"),
                    data.get("billing_email") or email,
                ),
            )
            org = cur.fetchone()
            cur.execute(
                "INSERT INTO public.organisation_members (organisation_id, user_id, role) VALUES (%s, %s, 'owner')",
                (org_id, user_id),
            )
            cur.execute(
                "INSERT INTO public.subscriptions (organisation_id, plan_code, billing_cycle, status) VALUES (%s, 'free', 'monthly', 'active')",
                (org_id,),
            )
            cur.execute(
                "INSERT INTO public.audit_logs (organisation_id, actor_user_id, action, resource_type, resource_id) VALUES (%s, %s, 'org.created', 'organisation', %s)",
                (org_id, user_id, org_id),
            )
            conn.commit()
            return {**org, "created_at": _iso(org["created_at"])}

    def get_organisation_detail(self, organisation_id: str) -> dict[str, Any] | None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT id::text, name, gstin, pan, country_code, state_code, billing_email, status, is_demo, created_at
                FROM public.organisations WHERE id = %s
                """,
                (organisation_id,),
            )
            org = cur.fetchone()
            if not org:
                return None
            cur.execute(
                """
                SELECT m.user_id::text, m.role, u.email
                FROM public.organisation_members m
                JOIN public.users u ON u.id = m.user_id
                WHERE m.organisation_id = %s
                ORDER BY m.created_at ASC
                """,
                (organisation_id,),
            )
            members = list(cur.fetchall())
            return {**org, "created_at": _iso(org["created_at"]), "members": members}

    def add_org_member(
        self,
        *,
        organisation_id: str,
        email: str,
        role: str,
        invited_by: str,
    ) -> dict[str, Any]:
        norm_email = email.lower()
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute("SELECT id::text, email FROM public.users WHERE lower(email) = %s", (norm_email,))
            target = cur.fetchone()
            if not target:
                tid = str(uuid.uuid4())
                cur.execute(
                    "INSERT INTO public.users (id, email) VALUES (%s, %s) RETURNING id::text, email",
                    (tid, norm_email),
                )
                target = cur.fetchone()
            cur.execute(
                """
                INSERT INTO public.organisation_members (organisation_id, user_id, role, invited_by)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (organisation_id, user_id) DO UPDATE SET role = EXCLUDED.role
                """,
                (organisation_id, target["id"], role, invited_by),
            )
            cur.execute(
                """
                INSERT INTO public.audit_logs (organisation_id, actor_user_id, action, resource_type, metadata)
                VALUES (%s, %s, 'org.member_added', 'organisation_member', %s::jsonb)
                """,
                (organisation_id, invited_by, json.dumps({"invited_user_id": target["id"], "role": role})),
            )
            conn.commit()
            return {"organisation_id": organisation_id, "user_id": target["id"], "email": target["email"], "role": role}

    def remove_org_member(
        self,
        *,
        organisation_id: str,
        target_user_id: str,
        actor_user_id: str,
    ) -> str:
        """Returns 'removed', 'not_found', or 'last_owner'."""
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT role FROM public.organisation_members WHERE organisation_id = %s AND user_id = %s",
                (organisation_id, target_user_id),
            )
            row = cur.fetchone()
            if not row:
                return "not_found"
            if row["role"] == "owner":
                cur.execute(
                    "SELECT count(*)::int AS cnt FROM public.organisation_members WHERE organisation_id = %s AND role = 'owner'",
                    (organisation_id,),
                )
                if cur.fetchone()["cnt"] <= 1:
                    return "last_owner"
            cur.execute(
                "DELETE FROM public.organisation_members WHERE organisation_id = %s AND user_id = %s",
                (organisation_id, target_user_id),
            )
            cur.execute(
                """
                INSERT INTO public.audit_logs (organisation_id, actor_user_id, action, resource_type, metadata)
                VALUES (%s, %s, 'org.member_removed', 'organisation_member', %s::jsonb)
                """,
                (organisation_id, actor_user_id, json.dumps({"removed_user_id": target_user_id})),
            )
            conn.commit()
            return "removed"

    # ── Company Sub-Resources & Vault Metadata ────────────────────────────────

    def get_company_full(self, company_id: str, organisation_id: str) -> dict[str, Any] | None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT id::text, organisation_id::text, legal_name, primary_sector, sectors,
                       country_code, state_code, registered_city, currency_code, annual_turnover,
                       avg_turnover_3y, consultancy_turnover, net_worth, years_experience,
                       employee_count, govt_project_count, has_gst, has_pan, is_blacklisted,
                       is_msme, is_dpiit_startup, branch_states, capability_summary, is_demo
                FROM public.company_profiles WHERE id = %s AND organisation_id = %s
                """,
                (company_id, organisation_id),
            )
            comp = cur.fetchone()
            if not comp:
                return None

            cur.execute(
                """
                SELECT id::text, project_name, client_name, is_government, sector, currency_code,
                       contract_value, completion_date, status, description, verified_status
                FROM public.company_experience WHERE company_id = %s AND organisation_id = %s
                ORDER BY completion_date DESC NULLS LAST
                """,
                (company_id, organisation_id),
            )
            exps = [
                {**e, "contract_value": _num(e["contract_value"]), "completion_date": _iso(e["completion_date"])}
                for e in cur.fetchall()
            ]

            cur.execute(
                """
                SELECT id::text, cert_type, cert_number, issuer, issued_date, expiry_date, verified_status
                FROM public.company_certifications WHERE company_id = %s AND organisation_id = %s
                """,
                (company_id, organisation_id),
            )
            certs = [
                {**c, "issued_date": _iso(c["issued_date"]), "expiry_date": _iso(c["expiry_date"])}
                for c in cur.fetchall()
            ]

            cur.execute(
                """
                SELECT id::text, doc_category, title, storage_path, mime_type, size_bytes,
                       sha256_hash, valid_from, valid_until, created_at
                FROM public.company_documents WHERE company_id = %s AND organisation_id = %s
                """,
                (company_id, organisation_id),
            )
            docs = [
                {**d, "valid_from": _iso(d["valid_from"]), "valid_until": _iso(d["valid_until"]), "created_at": _iso(d["created_at"])}
                for d in cur.fetchall()
            ]

            return {
                **comp,
                "annual_turnover": _num(comp["annual_turnover"]),
                "avg_turnover_3y": _num(comp["avg_turnover_3y"]),
                "consultancy_turnover": _num(comp["consultancy_turnover"]),
                "net_worth": _num(comp["net_worth"]),
                "years_experience": _num(comp["years_experience"]),
                "experience": exps,
                "certifications": certs,
                "documents": docs,
            }

    def update_company(
        self,
        *,
        company_id: str,
        organisation_id: str,
        actor_user_id: str,
        updates: dict[str, Any],
    ) -> dict[str, Any] | None:
        allowed = {
            "legal_name", "primary_sector", "sectors", "state_code", "registered_city",
            "annual_turnover", "avg_turnover_3y", "consultancy_turnover", "net_worth",
            "years_experience", "employee_count", "govt_project_count", "has_gst", "has_pan",
            "is_blacklisted", "is_msme", "is_dpiit_startup", "branch_states", "capability_summary",
        }
        clean = {k: v for k, v in updates.items() if k in allowed}
        if not clean:
            return self.get_company_full(company_id, organisation_id)

        set_parts = [f"{col} = %s" for col in clean]
        values = list(clean.values())
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                f"UPDATE public.company_profiles SET {', '.join(set_parts)} WHERE id = %s AND organisation_id = %s RETURNING id::text",
                [*values, company_id, organisation_id],
            )
            if not cur.fetchone():
                return None
            cur.execute(
                """
                INSERT INTO public.audit_logs (organisation_id, actor_user_id, action, resource_type, resource_id, metadata)
                VALUES (%s, %s, 'company.updated', 'company_profile', %s, %s::jsonb)
                """,
                (organisation_id, actor_user_id, company_id, json.dumps({"fields": sorted(clean.keys())})),
            )
            conn.commit()
        return self.get_company_full(company_id, organisation_id)

    def add_company_experience(
        self,
        *,
        organisation_id: str,
        company_id: str,
        data: dict[str, Any],
    ) -> dict[str, Any]:
        exp_id = str(uuid.uuid4())
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.company_experience (
                    id, organisation_id, company_id, project_name, client_name, is_government,
                    sector, currency_code, contract_value, completion_date, status, description
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id::text, organisation_id::text, company_id::text, project_name,
                          client_name, is_government, sector, currency_code, contract_value,
                          completion_date, status, description, created_at
                """,
                (
                    exp_id, organisation_id, company_id, data["project_name"], data["client_name"],
                    data.get("is_government", False), data["sector"], data.get("currency_code", "INR"),
                    data.get("contract_value"), data.get("completion_date"),
                    data.get("status", "completed"), data.get("description"),
                ),
            )
            row = cur.fetchone()
            conn.commit()
            return {
                **row,
                "contract_value": _num(row["contract_value"]),
                "completion_date": _iso(row["completion_date"]),
                "created_at": _iso(row["created_at"]),
            }

    def delete_company_experience(
        self,
        *,
        organisation_id: str,
        company_id: str,
        exp_id: str,
    ) -> bool:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "DELETE FROM public.company_experience WHERE id = %s AND company_id = %s AND organisation_id = %s RETURNING id",
                (exp_id, company_id, organisation_id),
            )
            deleted = cur.fetchone() is not None
            conn.commit()
            return deleted

    def add_company_certification(
        self,
        *,
        organisation_id: str,
        company_id: str,
        data: dict[str, Any],
    ) -> dict[str, Any]:
        cert_id = str(uuid.uuid4())
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.company_certifications (
                    id, organisation_id, company_id, cert_type, cert_number, issuer, issued_date, expiry_date
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id::text, organisation_id::text, company_id::text, cert_type, cert_number,
                          issuer, issued_date, expiry_date, verified_status, created_at
                """,
                (
                    cert_id, organisation_id, company_id, data["cert_type"], data.get("cert_number"),
                    data.get("issuer"), data.get("issued_date"), data.get("expiry_date"),
                ),
            )
            row = cur.fetchone()
            conn.commit()
            return {
                **row,
                "issued_date": _iso(row["issued_date"]),
                "expiry_date": _iso(row["expiry_date"]),
                "created_at": _iso(row["created_at"]),
            }

    def register_company_document(
        self,
        *,
        organisation_id: str,
        company_id: str,
        uploaded_by: str,
        data: dict[str, Any],
    ) -> dict[str, Any]:
        doc_id = str(uuid.uuid4())
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.company_documents (
                    id, organisation_id, company_id, doc_category, title, storage_path,
                    mime_type, size_bytes, sha256_hash, valid_from, valid_until, uploaded_by
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id::text, organisation_id::text, company_id::text, doc_category, title,
                          storage_path, mime_type, size_bytes, sha256_hash, valid_from, valid_until, created_at
                """,
                (
                    doc_id, organisation_id, company_id, data["doc_category"], data["title"],
                    data["storage_path"], data["mime_type"], data["size_bytes"],
                    data.get("sha256_hash"), data.get("valid_from"), data.get("valid_until"), uploaded_by,
                ),
            )
            row = cur.fetchone()
            cur.execute(
                """
                INSERT INTO public.audit_logs (organisation_id, actor_user_id, action, resource_type, resource_id)
                VALUES (%s, %s, 'company_document.registered', 'company_document', %s)
                """,
                (organisation_id, uploaded_by, doc_id),
            )
            conn.commit()
            return {
                **row,
                "valid_from": _iso(row["valid_from"]),
                "valid_until": _iso(row["valid_until"]),
                "created_at": _iso(row["created_at"]),
            }

    def get_company_document(self, doc_id: str, company_id: str, organisation_id: str) -> dict[str, Any] | None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT id::text, organisation_id::text, company_id::text, doc_category, title,
                       storage_path, mime_type, size_bytes
                FROM public.company_documents
                WHERE id = %s AND company_id = %s AND organisation_id = %s
                """,
                (doc_id, company_id, organisation_id),
            )
            return cur.fetchone()

    # ── Tender Docs, Events & Saved Searches ──────────────────────────────────

    def get_tender_documents(self, tender_id: str) -> dict[str, Any] | None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute("SELECT id::text, official_url FROM public.tenders WHERE id = %s", (tender_id,))
            tender = cur.fetchone()
            if not tender:
                return None
            cur.execute(
                """
                SELECT id::text, doc_type, file_name, source_file_url, mime_type, size_bytes,
                       sha256_hash, version_number, page_count, is_ocr_used, is_latest, published_at
                FROM public.tender_documents WHERE tender_id = %s ORDER BY version_number DESC
                """,
                (tender_id,),
            )
            items = [{**r, "published_at": _iso(r["published_at"])} for r in cur.fetchall()]
            return {"tender_id": tender_id, "official_url": tender["official_url"], "items": items, "total": len(items)}

    def get_tender_events(self, tender_id: str) -> dict[str, Any] | None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute("SELECT 1 FROM public.tenders WHERE id = %s", (tender_id,))
            if not cur.fetchone():
                return None
            cur.execute(
                """
                SELECT id::text, event_type, field_name, old_value, new_value, source_page, summary, detected_at
                FROM public.tender_events WHERE tender_id = %s ORDER BY detected_at DESC
                """,
                (tender_id,),
            )
            items = [{**r, "detected_at": _iso(r["detected_at"])} for r in cur.fetchall()]
            return {"tender_id": tender_id, "items": items, "total": len(items)}

    def create_saved_search(
        self,
        *,
        organisation_id: str,
        user_id: str,
        data: dict[str, Any],
    ) -> dict[str, Any]:
        sid = str(uuid.uuid4())
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.saved_searches (id, organisation_id, user_id, name, filters, alert_enabled, frequency)
                VALUES (%s, %s, %s, %s, %s::jsonb, %s, %s)
                RETURNING id::text, organisation_id::text, user_id::text, name, filters, alert_enabled, frequency, created_at
                """,
                (
                    sid, organisation_id, user_id, data["name"],
                    json.dumps(data.get("filters", {})), data.get("alert_enabled", True),
                    data.get("frequency", "daily"),
                ),
            )
            row = cur.fetchone()
            conn.commit()
            return {**row, "created_at": _iso(row["created_at"])}

    def list_saved_searches(self, organisation_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT id::text, organisation_id::text, user_id::text, name, filters, alert_enabled, frequency, created_at
                FROM public.saved_searches WHERE organisation_id = %s ORDER BY created_at DESC
                """,
                (organisation_id,),
            )
            return [{**r, "created_at": _iso(r["created_at"])} for r in cur.fetchall()]

    # ── AI Extraction & Metering ──────────────────────────────────────────────

    def get_ai_usage_this_month(self, organisation_id: str) -> int:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT coalesce(sum(quantity), 0)::int AS used
                FROM public.usage_events
                WHERE organisation_id = %s
                  AND event_type = 'ai_analysis'
                  AND date_trunc('month', occurred_at) = date_trunc('month', now())
                """,
                (organisation_id,),
            )
            return cur.fetchone()["used"]

    def get_latest_extraction(self, tender_id: str) -> dict[str, Any] | None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT payload FROM public.tender_extractions
                WHERE tender_id = %s ORDER BY extraction_version DESC, created_at DESC LIMIT 1
                """,
                (tender_id,),
            )
            row = cur.fetchone()
            return row["payload"] if row else None

    def record_ai_usage(self, organisation_id: str, tender_id: str) -> None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.usage_events (organisation_id, event_type, quantity, reference_id)
                VALUES (%s, 'ai_analysis', 1, %s)
                """,
                (organisation_id, tender_id),
            )
            conn.commit()

    # ── Assessments, Checklists, Calendar & Subscriptions ─────────────────────

    def list_company_matches(
        self,
        *,
        organisation_id: str,
        company_id: str,
        decision: str | None = None,
        min_score: float | None = None,
    ) -> list[dict[str, Any]]:
        clauses = ["a.organisation_id = %s", "a.company_id = %s"]
        params: list[Any] = [organisation_id, company_id]
        if decision:
            clauses.append("a.decision = %s")
            params.append(decision)
        if min_score is not None:
            clauses.append("a.weighted_score >= %s")
            params.append(min_score)
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT DISTINCT ON (a.tender_id)
                       a.id::text, a.organisation_id::text, a.company_id::text, a.tender_id::text,
                       t.title AS tender_title, a.decision, a.weighted_score, a.coverage_percent,
                       a.dimension_scores, a.mandatory_failures_count, a.unknown_count,
                       a.review_count, a.recommendation_text, a.is_demo, a.assessed_at
                FROM public.eligibility_assessments a
                JOIN public.tenders t ON t.id = a.tender_id
                WHERE {' AND '.join(clauses)}
                ORDER BY a.tender_id, a.assessment_version DESC
                """,
                params,
            )
            items = [
                {
                    **r,
                    "weighted_score": float(r["weighted_score"]),
                    "coverage_percent": float(r["coverage_percent"]),
                    "assessed_at": _iso(r["assessed_at"]),
                }
                for r in cur.fetchall()
            ]
            items.sort(key=lambda r: r["weighted_score"], reverse=True)
            return items

    def get_assessment_detail(self, assessment_id: str, organisation_id: str) -> dict[str, Any] | None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT a.id::text, a.organisation_id::text, a.company_id::text, a.tender_id::text,
                       t.title AS tender_title, a.engine_version, a.decision, a.weighted_score,
                       a.coverage_percent, a.dimension_scores, a.mandatory_failures_count,
                       a.unknown_count, a.review_count, a.recommendation_text, a.is_demo, a.assessed_at
                FROM public.eligibility_assessments a
                JOIN public.tenders t ON t.id = a.tender_id
                WHERE a.id = %s AND a.organisation_id = %s
                """,
                (assessment_id, organisation_id),
            )
            row = cur.fetchone()
            if not row:
                return None
            cur.execute(
                """
                SELECT e.requirement_id::text, r.taxonomy_code, r.title, e.status, e.rationale,
                       e.human_override_status, e.human_override_note, e.overridden_by::text, e.overridden_at
                FROM public.eligibility_evidence e
                JOIN public.tender_requirements r ON r.id = e.requirement_id
                WHERE e.assessment_id = %s AND e.organisation_id = %s
                """,
                (assessment_id, organisation_id),
            )
            evidence = [{**e, "overridden_at": _iso(e["overridden_at"])} for e in cur.fetchall()]
            return {
                **row,
                "weighted_score": float(row["weighted_score"]),
                "coverage_percent": float(row["coverage_percent"]),
                "assessed_at": _iso(row["assessed_at"]),
                "results": evidence,
            }

    def override_evidence(
        self,
        *,
        assessment_id: str,
        requirement_id: str,
        organisation_id: str,
        actor_user_id: str,
        override_status: str,
        note: str,
    ) -> dict[str, Any] | None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                UPDATE public.eligibility_evidence
                SET human_override_status = %s, human_override_note = %s,
                    overridden_by = %s, overridden_at = now()
                WHERE assessment_id = %s AND requirement_id = %s AND organisation_id = %s
                RETURNING requirement_id::text, human_override_status AS override_status,
                          human_override_note AS note, overridden_by::text, overridden_at
                """,
                (override_status, note, actor_user_id, assessment_id, requirement_id, organisation_id),
            )
            row = cur.fetchone()
            if not row:
                return None
            cur.execute(
                """
                INSERT INTO public.audit_logs (organisation_id, actor_user_id, action, resource_type, resource_id, metadata)
                VALUES (%s, %s, 'eligibility.evidence_overridden', 'eligibility_assessment', %s, %s::jsonb)
                """,
                (
                    organisation_id, actor_user_id, assessment_id,
                    json.dumps({"requirement_id": requirement_id, "override_status": override_status, "note": note}),
                ),
            )
            conn.commit()
            return {**row, "overridden_at": _iso(row["overridden_at"])}

    def update_saved_tender(
        self,
        *,
        saved_id: str,
        organisation_id: str,
        updates: dict[str, Any],
    ) -> dict[str, Any] | None:
        allowed = {"stage", "assigned_to", "notes"}
        clean = {k: v for k, v in updates.items() if k in allowed}
        with self._connect() as conn, conn.cursor() as cur:
            if clean:
                set_sql = ", ".join(f"{k} = %s" for k in clean)
                cur.execute(
                    f"UPDATE public.saved_tenders SET {set_sql} WHERE id = %s AND organisation_id = %s RETURNING id::text, organisation_id::text, tender_id::text, stage, assigned_to::text, notes",
                    [*clean.values(), saved_id, organisation_id],
                )
            else:
                cur.execute(
                    "SELECT id::text, organisation_id::text, tender_id::text, stage, assigned_to::text, notes FROM public.saved_tenders WHERE id = %s AND organisation_id = %s",
                    (saved_id, organisation_id),
                )
            row = cur.fetchone()
            conn.commit()
            return row

    def get_saved_checklist(self, saved_id: str, organisation_id: str) -> list[dict[str, Any]] | None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT 1 FROM public.saved_tenders WHERE id = %s AND organisation_id = %s",
                (saved_id, organisation_id),
            )
            if not cur.fetchone():
                return None
            cur.execute(
                """
                SELECT id::text, saved_tender_id::text, requirement_id::text, title, category,
                       status, linked_document_id::text, assigned_to::text, due_at
                FROM public.bid_checklist_items
                WHERE saved_tender_id = %s AND organisation_id = %s
                """,
                (saved_id, organisation_id),
            )
            return [{**r, "due_at": _iso(r["due_at"])} for r in cur.fetchall()]

    def update_checklist_item(
        self,
        *,
        saved_id: str,
        item_id: str,
        organisation_id: str,
        updates: dict[str, Any],
    ) -> dict[str, Any] | None:
        allowed = {"status", "linked_document_id", "assigned_to", "due_at"}
        clean = {k: v for k, v in updates.items() if k in allowed}
        if not clean:
            return None
        with self._connect() as conn, conn.cursor() as cur:
            set_sql = ", ".join(f"{k} = %s" for k in clean)
            cur.execute(
                f"""
                UPDATE public.bid_checklist_items SET {set_sql}
                WHERE id = %s AND saved_tender_id = %s AND organisation_id = %s
                RETURNING id::text, saved_tender_id::text, title, category, status, linked_document_id::text, assigned_to::text, due_at
                """,
                [*clean.values(), item_id, saved_id, organisation_id],
            )
            row = cur.fetchone()
            conn.commit()
            return {**row, "due_at": _iso(row["due_at"])} if row else None

    def get_calendar_events(self, organisation_id: str) -> list[dict[str, Any]]:
        entries: list[dict[str, Any]] = []
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT t.id::text AS tender_id, t.title, t.pre_bid_at, t.submission_deadline_at
                FROM public.saved_tenders s
                JOIN public.tenders t ON t.id = s.tender_id
                WHERE s.organisation_id = %s
                """,
                (organisation_id,),
            )
            for row in cur.fetchall():
                if row["pre_bid_at"]:
                    entries.append({"type": "pre_bid", "tender_id": row["tender_id"], "title": row["title"], "at": _iso(row["pre_bid_at"])})
                if row["submission_deadline_at"]:
                    entries.append({"type": "submission_deadline", "tender_id": row["tender_id"], "title": row["title"], "at": _iso(row["submission_deadline_at"])})
            cur.execute(
                """
                SELECT company_id::text, cert_type, expiry_date
                FROM public.company_certifications
                WHERE organisation_id = %s AND expiry_date IS NOT NULL
                """,
                (organisation_id,),
            )
            for row in cur.fetchall():
                entries.append({"type": "certification_expiry", "company_id": row["company_id"], "title": f"{row['cert_type']} certificate expiry", "at": _iso(row["expiry_date"])})
        entries.sort(key=lambda e: e["at"] or "")
        return entries

    def get_org_subscription_detail(self, organisation_id: str) -> dict[str, Any]:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT id::text, organisation_id::text, plan_code, billing_cycle, status,
                       is_founding_member, current_period_start, current_period_end
                FROM public.subscriptions WHERE organisation_id = %s ORDER BY created_at DESC LIMIT 1
                """,
                (organisation_id,),
            )
            sub = cur.fetchone()
            if sub:
                sub = {
                    **sub,
                    "current_period_start": _iso(sub["current_period_start"]),
                    "current_period_end": _iso(sub["current_period_end"]),
                }
            cur.execute("SELECT count(*)::int AS cnt FROM public.company_profiles WHERE organisation_id = %s", (organisation_id,))
            profiles = cur.fetchone()["cnt"]
            cur.execute("SELECT count(*)::int AS cnt FROM public.organisation_members WHERE organisation_id = %s", (organisation_id,))
            seats = cur.fetchone()["cnt"]
            cur.execute("SELECT count(*)::int AS cnt FROM public.saved_tenders WHERE organisation_id = %s", (organisation_id,))
            saved = cur.fetchone()["cnt"]
        return {"subscription": sub, "usage": {"company_profiles": profiles, "seats": seats, "saved_tenders": saved}}

    # ── Notifications ─────────────────────────────────────────────────────────

    def list_notifications(self, user_id: str) -> dict[str, Any]:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT id::text, organisation_id::text, user_id::text, tender_id::text,
                       channel, notification_type, title, body, status, sent_at, read_at, created_at
                FROM public.notifications WHERE user_id = %s ORDER BY created_at DESC
                """,
                (user_id,),
            )
            items = [
                {**r, "sent_at": _iso(r["sent_at"]), "read_at": _iso(r["read_at"]), "created_at": _iso(r["created_at"])}
                for r in cur.fetchall()
            ]
            unread = sum(1 for i in items if i["read_at"] is None)
            return {"items": items, "total": len(items), "unread_count": unread}

    def mark_notification_read(self, notification_id: str, user_id: str) -> dict[str, Any] | None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                UPDATE public.notifications SET read_at = now(), status = 'read'
                WHERE id = %s AND user_id = %s
                RETURNING id::text, status, read_at
                """,
                (notification_id, user_id),
            )
            row = cur.fetchone()
            conn.commit()
            return {**row, "read_at": _iso(row["read_at"])} if row else None

    def update_notification_prefs(self, user_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                UPDATE public.users SET notification_prefs = notification_prefs || %s::jsonb
                WHERE id = %s RETURNING notification_prefs
                """,
                (json.dumps(updates), user_id),
            )
            row = cur.fetchone()
            conn.commit()
            return row["notification_prefs"] if row else None

    # ── Admin Monitoring & Dedup Review ───────────────────────────────────────

    def list_data_sources(self) -> list[dict[str, Any]]:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT code, name, official_url, country_code, region_code, compliance_status,
                       redistribution_status, docs_download_allowed, is_enabled, terms_reviewed_at
                FROM public.data_sources ORDER BY code ASC
                """
            )
            return [{**r, "terms_reviewed_at": _iso(r["terms_reviewed_at"])} for r in cur.fetchall()]

    def get_data_source(self, code: str) -> dict[str, Any] | None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT id::text, code, name, official_url, compliance_status, is_enabled
                FROM public.data_sources WHERE code = %s
                """,
                (code,),
            )
            return cur.fetchone()

    def enqueue_source_run(self, source_id: str, source_code: str, admin_user_id: str) -> dict[str, Any]:
        run_id = str(uuid.uuid4())
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.ingestion_runs (id, source_id, status)
                VALUES (%s, %s, 'queued') RETURNING id::text, status, started_at
                """,
                (run_id, source_id),
            )
            row = cur.fetchone()
            cur.execute(
                """
                INSERT INTO public.audit_logs (actor_user_id, action, resource_type, metadata)
                VALUES (%s, 'admin.source_triggered', 'data_source', %s::jsonb)
                """,
                (admin_user_id, json.dumps({"source_code": source_code, "run_id": run_id})),
            )
            conn.commit()
            return {"id": row["id"], "source_code": source_code, "status": row["status"], "started_at": _iso(row["started_at"])}

    def list_ingestion_runs(self, *, source_code: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        params: list[Any] = []
        where_sql = ""
        if source_code:
            where_sql = "WHERE ds.code = %s"
            params.append(source_code)
        params.append(limit)
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT r.id::text, ds.code AS source_code, r.status, r.records_seen,
                       r.records_inserted, r.records_updated, r.error_message, r.started_at, r.finished_at
                FROM public.ingestion_runs r
                JOIN public.data_sources ds ON ds.id = r.source_id
                {where_sql}
                ORDER BY r.started_at DESC LIMIT %s
                """,
                params,
            )
            return [
                {**r, "started_at": _iso(r["started_at"]), "finished_at": _iso(r["finished_at"])}
                for r in cur.fetchall()
            ]

    def list_dedup_review_groups(self, *, include_resolved: bool = False) -> list[dict[str, Any]]:
        where_sql = "" if include_resolved else "WHERE needs_admin_review = true"
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT id::text, canonical_key, confidence, match_method, needs_admin_review,
                       resolved_by::text, resolved_at, created_at
                FROM public.canonical_tender_groups {where_sql} ORDER BY created_at DESC
                """
            )
            return [
                {
                    **r,
                    "confidence": float(r["confidence"]),
                    "resolved_at": _iso(r["resolved_at"]),
                    "created_at": _iso(r["created_at"]),
                }
                for r in cur.fetchall()
            ]

    def resolve_dedup_group(
        self,
        *,
        group_id: str,
        resolution: str,
        note: str,
        admin_user_id: str,
    ) -> dict[str, Any] | None:
        now_iso = datetime.now(UTC).isoformat()
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                UPDATE public.canonical_tender_groups
                SET needs_admin_review = false, resolved_by = %s, resolved_at = now()
                WHERE id = %s
                RETURNING id::text, canonical_key, confidence, match_method, needs_admin_review, resolved_at
                """,
                (admin_user_id, group_id),
            )
            row = cur.fetchone()
            if not row:
                return None
            cur.execute(
                """
                INSERT INTO public.audit_logs (actor_user_id, action, resource_type, metadata)
                VALUES (%s, 'admin.dedup_resolved', 'canonical_tender_group', %s::jsonb)
                """,
                (admin_user_id, json.dumps({"group_id": group_id, "resolution": resolution, "note": note})),
            )
            conn.commit()
            return {
                **row,
                "confidence": float(row["confidence"]),
                "resolution": resolution,
                "resolution_note": note,
                "resolved_at": _iso(row["resolved_at"]) or now_iso,
            }
