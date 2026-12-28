-- BidSutra RLS & Constraint Verification Suite (run on test DB only; rolls back or uses isolated IDs)
-- Tests cross-tenant isolation, privilege escalation prevention, anon denial, FTS search, and verified-deadline constraint.

\set ON_ERROR_STOP on

BEGIN;

-- Grant table privileges simulating Supabase default public grants (RLS must still enforce isolation).
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO authenticated;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO anon;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public TO anon, authenticated;

-- Create two isolated orgs and users as superuser
INSERT INTO public.users (id, email, full_name, is_platform_admin) VALUES
    ('11111111-1111-4111-8111-111111111111', 'alice@orga.test', 'Alice Owner', false),
    ('22222222-2222-4222-8222-222222222222', 'bob@orgb.test', 'Bob Owner', false),
    ('33333333-3333-4333-8333-333333333333', 'viewer@orga.test', 'Vera Viewer', false);

INSERT INTO public.organisations (id, name, state_code) VALUES
    ('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa', 'Org A Pvt Ltd', 'IN-MH'),
    ('bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb', 'Org B Pvt Ltd', 'IN-DL');

INSERT INTO public.organisation_members (organisation_id, user_id, role) VALUES
    ('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa', '11111111-1111-4111-8111-111111111111', 'owner'),
    ('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa', '33333333-3333-4333-8333-333333333333', 'viewer'),
    ('bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb', '22222222-2222-4222-8222-222222222222', 'owner');

INSERT INTO public.company_profiles (id, organisation_id, legal_name, primary_sector, state_code) VALUES
    ('aaaa1111-1111-4111-8111-111111111111', 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa', 'Org A IT Co', 'it_software', 'IN-MH'),
    ('bbbb2222-2222-4222-8222-222222222222', 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb', 'Org B Advisory', 'consultancy', 'IN-DL');

INSERT INTO public.billing_webhook_events (provider, provider_event_id, event_type, signature_verified, payload) VALUES
    ('razorpay', 'evt_rls_test_001', 'subscription.charged', true, '{}'::jsonb);

-- ── Test 1: Verified tender without deadline MUST fail CHECK constraint ──────
DO $$
DECLARE
    v_src uuid;
BEGIN
    SELECT id INTO v_src FROM public.data_sources WHERE code = 'cppp';
    BEGIN
        INSERT INTO public.tenders (primary_source_id, title, official_url, verification_status, submission_deadline_at)
        VALUES (v_src, 'Bad Verified Tender', 'https://eprocure.gov.in', 'verified', NULL);
        RAISE EXCEPTION 'FAIL: chk_verified_requires_deadline did not reject NULL deadline';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE 'PASS: chk_verified_requires_deadline rejected NULL deadline';
    END;
END $$;

-- ── Test 2: Full-Text Search trigger populates search_vector ─────────────────
DO $$
DECLARE
    v_hits integer;
BEGIN
    SELECT count(*) INTO v_hits
    FROM public.tenders
    WHERE search_vector @@ plainto_tsquery('english', 'PMU advisory');
    IF v_hits < 1 THEN
        RAISE EXCEPTION 'FAIL: FTS query did not find demo PMU tender';
    END IF;
    RAISE NOTICE 'PASS: FTS search_vector matched % row(s)', v_hits;
END $$;

-- ── Test 3: Alice (Org A owner) sees ONLY Org A company profiles ─────────────
SET LOCAL ROLE authenticated;
SELECT set_config('request.jwt.claim.sub', '11111111-1111-4111-8111-111111111111', true);

DO $$
DECLARE
    v_cnt integer;
    v_other integer;
    v_webhooks integer;
BEGIN
    SELECT count(*) INTO v_cnt FROM public.company_profiles;
    SELECT count(*) INTO v_other FROM public.company_profiles WHERE organisation_id = 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb';
    SELECT count(*) INTO v_webhooks FROM public.billing_webhook_events;

    IF v_cnt <> 1 OR v_other <> 0 THEN
        RAISE EXCEPTION 'FAIL: Alice saw % total / % Org B profiles', v_cnt, v_other;
    END IF;
    IF v_webhooks <> 0 THEN
        RAISE EXCEPTION 'FAIL: authenticated user read % billing_webhook_events', v_webhooks;
    END IF;

    -- Self-escalation attempt must fail
    BEGIN
        UPDATE public.users SET is_platform_admin = true WHERE id = '11111111-1111-4111-8111-111111111111';
        RAISE EXCEPTION 'FAIL: Alice escalated is_platform_admin';
    EXCEPTION WHEN insufficient_privilege THEN
        RAISE NOTICE 'PASS: users_update_self blocked is_platform_admin self-escalation';
    END;

    -- Cross-tenant insert attempt must fail
    BEGIN
        INSERT INTO public.company_profiles (organisation_id, legal_name, primary_sector)
        VALUES ('bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb', 'Injected Co', 'it_software');
        RAISE EXCEPTION 'FAIL: Alice inserted into Org B';
    EXCEPTION WHEN insufficient_privilege THEN
        RAISE NOTICE 'PASS: RLS blocked cross-tenant INSERT into Org B';
    END;

    RAISE NOTICE 'PASS: Alice isolated to Org A (1 profile, 0 Org B, 0 webhooks)';
END $$;

-- ── Test 4: Viewer (Org A viewer) can READ Org A but CANNOT write ────────────
SELECT set_config('request.jwt.claim.sub', '33333333-3333-4333-8333-333333333333', true);

DO $$
DECLARE
    v_cnt integer;
BEGIN
    SELECT count(*) INTO v_cnt FROM public.company_profiles;
    IF v_cnt <> 1 THEN
        RAISE EXCEPTION 'FAIL: Viewer expected 1 profile, saw %', v_cnt;
    END IF;
    BEGIN
        INSERT INTO public.company_profiles (organisation_id, legal_name, primary_sector)
        VALUES ('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa', 'Viewer Unauthorized Co', 'it_software');
        RAISE EXCEPTION 'FAIL: Viewer inserted company_profile';
    EXCEPTION WHEN insufficient_privilege THEN
        RAISE NOTICE 'PASS: RLS blocked viewer INSERT on company_profiles';
    END;
END $$;

-- ── Test 5: Anon cannot read private tables or requirements ──────────────────
SET LOCAL ROLE anon;
SELECT set_config('request.jwt.claim.sub', '', true);

DO $$
DECLARE
    v_profiles integer;
    v_reqs integer;
    v_webhooks integer;
BEGIN
    SELECT count(*) INTO v_profiles FROM public.company_profiles;
    SELECT count(*) INTO v_reqs FROM public.tender_requirements;
    SELECT count(*) INTO v_webhooks FROM public.billing_webhook_events;
    IF v_profiles <> 0 OR v_reqs <> 0 OR v_webhooks <> 0 THEN
        RAISE EXCEPTION 'FAIL: anon read profiles=%, reqs=%, webhooks=%', v_profiles, v_reqs, v_webhooks;
    END IF;
    RAISE NOTICE 'PASS: anon blocked from private tables and gated tender_requirements';
END $$;

ROLLBACK;
