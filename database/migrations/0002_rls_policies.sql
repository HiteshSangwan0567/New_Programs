-- BidSutra Migration 0002: Row-Level Security (RLS) Policies
-- Designed for Supabase PostgreSQL where auth.uid() returns the verified JWT subject UUID.
-- Default posture: deny all unless explicitly permitted. service_role bypasses RLS.

-- ── Membership helper functions ───────────────────────────────────────────────

CREATE OR REPLACE FUNCTION public.is_org_member(target_org_id uuid)
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM public.organisation_members m
        WHERE m.organisation_id = target_org_id
          AND m.user_id = auth.uid()
    );
$$;

CREATE OR REPLACE FUNCTION public.has_org_role(target_org_id uuid, allowed_roles text[])
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM public.organisation_members m
        WHERE m.organisation_id = target_org_id
          AND m.user_id = auth.uid()
          AND m.role = ANY(allowed_roles)
    );
$$;

CREATE OR REPLACE FUNCTION public.is_platform_admin()
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM public.users u
        WHERE u.id = auth.uid()
          AND u.is_platform_admin = true
    );
$$;

-- ── Enable RLS on EVERY table ─────────────────────────────────────────────────

ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.organisations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.organisation_members ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.company_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.company_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.company_experience ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.company_certifications ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.data_sources ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.ingestion_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.buyers ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.canonical_tender_groups ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.tenders ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.tender_sources ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.tender_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.requirement_taxonomy ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.tender_extractions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.tender_requirements ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.tender_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.eligibility_assessments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.eligibility_evidence ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.saved_tenders ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.bid_checklist_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.saved_searches ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.notifications ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.job_queue ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.plans ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.subscriptions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.billing_webhook_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.usage_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.audit_logs ENABLE ROW LEVEL SECURITY;

-- ── Identity & Tenancy Policies ───────────────────────────────────────────────

CREATE POLICY users_select_self ON public.users
    FOR SELECT USING (id = auth.uid() OR public.is_platform_admin());
CREATE POLICY users_update_self ON public.users
    FOR UPDATE USING (id = auth.uid())
    WITH CHECK (id = auth.uid() AND is_platform_admin = public.is_platform_admin());

CREATE POLICY orgs_select_member ON public.organisations
    FOR SELECT USING (public.is_org_member(id) OR public.is_platform_admin());
CREATE POLICY orgs_update_admin ON public.organisations
    FOR UPDATE USING (public.has_org_role(id, ARRAY['owner', 'admin']))
    WITH CHECK (public.has_org_role(id, ARRAY['owner', 'admin']));

CREATE POLICY org_members_select_member ON public.organisation_members
    FOR SELECT USING (public.is_org_member(organisation_id) OR public.is_platform_admin());
CREATE POLICY org_members_manage_admin ON public.organisation_members
    FOR ALL USING (public.has_org_role(organisation_id, ARRAY['owner', 'admin']))
    WITH CHECK (public.has_org_role(organisation_id, ARRAY['owner', 'admin']));

-- ── Company Intelligence & Private Vault Policies ─────────────────────────────

CREATE POLICY company_profiles_select ON public.company_profiles
    FOR SELECT USING (public.is_org_member(organisation_id));
CREATE POLICY company_profiles_write ON public.company_profiles
    FOR ALL USING (public.has_org_role(organisation_id, ARRAY['owner', 'admin', 'member']))
    WITH CHECK (public.has_org_role(organisation_id, ARRAY['owner', 'admin', 'member']));

CREATE POLICY company_documents_select ON public.company_documents
    FOR SELECT USING (public.is_org_member(organisation_id));
CREATE POLICY company_documents_write ON public.company_documents
    FOR ALL USING (public.has_org_role(organisation_id, ARRAY['owner', 'admin', 'member']))
    WITH CHECK (public.has_org_role(organisation_id, ARRAY['owner', 'admin', 'member']));

CREATE POLICY company_experience_select ON public.company_experience
    FOR SELECT USING (public.is_org_member(organisation_id));
CREATE POLICY company_experience_write ON public.company_experience
    FOR ALL USING (public.has_org_role(organisation_id, ARRAY['owner', 'admin', 'member']))
    WITH CHECK (public.has_org_role(organisation_id, ARRAY['owner', 'admin', 'member']));

CREATE POLICY company_certs_select ON public.company_certifications
    FOR SELECT USING (public.is_org_member(organisation_id));
CREATE POLICY company_certs_write ON public.company_certifications
    FOR ALL USING (public.has_org_role(organisation_id, ARRAY['owner', 'admin', 'member']))
    WITH CHECK (public.has_org_role(organisation_id, ARRAY['owner', 'admin', 'member']));

-- ── Shared Procurement Reference Data (Read-Only for Customers) ───────────────

CREATE POLICY data_sources_read_all ON public.data_sources
    FOR SELECT USING (true);
CREATE POLICY buyers_read_all ON public.buyers
    FOR SELECT USING (true);
CREATE POLICY requirement_taxonomy_read_all ON public.requirement_taxonomy
    FOR SELECT USING (true);
CREATE POLICY plans_read_active ON public.plans
    FOR SELECT USING (is_active = true OR public.is_platform_admin());

CREATE POLICY tenders_read_non_draft ON public.tenders
    FOR SELECT USING (status <> 'draft' OR public.is_platform_admin());
CREATE POLICY tender_sources_read_auth ON public.tender_sources
    FOR SELECT USING (auth.uid() IS NOT NULL OR public.is_platform_admin());
CREATE POLICY tender_documents_read_auth ON public.tender_documents
    FOR SELECT USING (auth.uid() IS NOT NULL OR public.is_platform_admin());
CREATE POLICY tender_extractions_read_auth ON public.tender_extractions
    FOR SELECT USING (auth.uid() IS NOT NULL OR public.is_platform_admin());
CREATE POLICY tender_requirements_read_auth ON public.tender_requirements
    FOR SELECT USING (auth.uid() IS NOT NULL OR public.is_platform_admin());
CREATE POLICY tender_events_read_auth ON public.tender_events
    FOR SELECT USING (auth.uid() IS NOT NULL OR public.is_platform_admin());

-- Admin-only operational tables (service_role bypasses RLS; clients denied unless platform admin for reads)
CREATE POLICY ingestion_runs_admin_read ON public.ingestion_runs
    FOR SELECT USING (public.is_platform_admin());
CREATE POLICY canonical_groups_admin_read ON public.canonical_tender_groups
    FOR SELECT USING (public.is_platform_admin());
-- job_queue and billing_webhook_events intentionally have NO user/anon policies (service_role only).

-- ── Assessments, Saved Workspace, Notifications & Billing Policies ────────────

CREATE POLICY assessments_select ON public.eligibility_assessments
    FOR SELECT USING (public.is_org_member(organisation_id));
CREATE POLICY assessments_write ON public.eligibility_assessments
    FOR INSERT WITH CHECK (public.has_org_role(organisation_id, ARRAY['owner', 'admin', 'member']));

CREATE POLICY evidence_select ON public.eligibility_evidence
    FOR SELECT USING (public.is_org_member(organisation_id));
CREATE POLICY evidence_override_write ON public.eligibility_evidence
    FOR UPDATE USING (public.has_org_role(organisation_id, ARRAY['owner', 'admin', 'member']))
    WITH CHECK (public.has_org_role(organisation_id, ARRAY['owner', 'admin', 'member']));

CREATE POLICY saved_tenders_select ON public.saved_tenders
    FOR SELECT USING (public.is_org_member(organisation_id));
CREATE POLICY saved_tenders_write ON public.saved_tenders
    FOR ALL USING (public.has_org_role(organisation_id, ARRAY['owner', 'admin', 'member']))
    WITH CHECK (public.has_org_role(organisation_id, ARRAY['owner', 'admin', 'member']));

CREATE POLICY checklist_select ON public.bid_checklist_items
    FOR SELECT USING (public.is_org_member(organisation_id));
CREATE POLICY checklist_write ON public.bid_checklist_items
    FOR ALL USING (public.has_org_role(organisation_id, ARRAY['owner', 'admin', 'member']))
    WITH CHECK (public.has_org_role(organisation_id, ARRAY['owner', 'admin', 'member']));

CREATE POLICY saved_searches_select ON public.saved_searches
    FOR SELECT USING (public.is_org_member(organisation_id));
CREATE POLICY saved_searches_write ON public.saved_searches
    FOR ALL USING (user_id = auth.uid() AND public.is_org_member(organisation_id))
    WITH CHECK (user_id = auth.uid() AND public.is_org_member(organisation_id));

CREATE POLICY notifications_select_self ON public.notifications
    FOR SELECT USING (user_id = auth.uid());
CREATE POLICY notifications_update_self ON public.notifications
    FOR UPDATE USING (user_id = auth.uid())
    WITH CHECK (user_id = auth.uid());

CREATE POLICY subscriptions_select_member ON public.subscriptions
    FOR SELECT USING (public.is_org_member(organisation_id) OR public.is_platform_admin());
-- Subscription mutations are strictly performed server-side by service_role after verified webhooks.

CREATE POLICY usage_events_select_member ON public.usage_events
    FOR SELECT USING (public.is_org_member(organisation_id) OR public.is_platform_admin());

CREATE POLICY audit_logs_select_admin ON public.audit_logs
    FOR SELECT USING (public.has_org_role(organisation_id, ARRAY['owner', 'admin']) OR public.is_platform_admin());
