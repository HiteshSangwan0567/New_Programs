-- BidSutra DEVELOPMENT ONLY Seed 002: Illustrative Demo Data
-- WARNING: DO NOT run in production! Every entity is flagged is_demo = true / verification_status = 'demo'.
-- Numbers and entities below are completely fictional examples for local UI/API development.

DO $$
DECLARE
    v_source_mh uuid;
    v_source_cppp uuid;
    v_buyer_id uuid := '00000000-0000-4000-8000-000000000101';
    v_tender_it uuid := '00000000-0000-4000-8000-000000000201';
    v_tender_pmu uuid := '00000000-0000-4000-8000-000000000202';
    v_org_id uuid := '00000000-0000-4000-8000-000000000301';
    v_company_id uuid := '00000000-0000-4000-8000-000000000401';
BEGIN
    SELECT id INTO v_source_mh FROM public.data_sources WHERE code = 'maharashtra';
    SELECT id INTO v_source_cppp FROM public.data_sources WHERE code = 'cppp';

    IF v_source_mh IS NULL OR v_source_cppp IS NULL THEN
        RAISE EXCEPTION 'Run 001_seed_plans_and_sources.sql before 002_dev_demo_data.sql';
    END IF;

    INSERT INTO public.buyers (id, name, normalised_name, department_type, country_code, region_code)
    VALUES (v_buyer_id, 'Example State IT Department (DEMO)', 'example state it department demo', 'state_dept', 'IN', 'IN-MH')
    ON CONFLICT (id) DO NOTHING;

    INSERT INTO public.tenders (
        id, buyer_id, primary_source_id, title, reference_no, normalised_ref_no,
        description, sector, sub_sector_tags, procurement_type, country_code, region_code,
        currency_code, estimated_value, emd_amount, tender_fee,
        published_at, submission_deadline_at, status, quality_score,
        verification_status, official_url, is_demo
    ) VALUES
    (
        v_tender_it, v_buyer_id, v_source_mh,
        '[DEMO] IT System Development and 24-Month Maintenance',
        'DEMO/MH/IT/2026/001', 'DEMOMHIT2026001',
        'Illustrative development-only tender record. Not a real government tender.',
        'it_software', ARRAY['web_app', 'amc', 'cloud'], 'services', 'IN', 'IN-MH',
        'INR', 25000000.00, 500000.00, 5000.00,
        now() - interval '5 days', now() + interval '21 days', 'active', 0,
        'demo', 'https://mahatenders.gov.in', true
    ),
    (
        v_tender_pmu, v_buyer_id, v_source_cppp,
        '[DEMO] Project Management Unit (PMU) Advisory Services',
        'DEMO/CPPP/PMU/2026/002', 'DEMOCPPPPMU2026002',
        'Illustrative development-only consultancy tender record. Not a real government tender.',
        'consultancy', ARRAY['pmu', 'advisory', 'mis'], 'consultancy', 'IN', 'IN-CENTRAL',
        'INR', 18000000.00, NULL, NULL,
        now() - interval '3 days', now() + interval '18 days', 'active', 0,
        'demo', 'https://eprocure.gov.in', true
    )
    ON CONFLICT (id) DO NOTHING;

    INSERT INTO public.tender_requirements (
        tender_id, taxonomy_code, requirement_type, title, clause_ref, source_page,
        verbatim_text, operator, expected_numeric, expected_unit, period_years, metric_type, is_mandatory, confidence, needs_review
    ) VALUES
    (
        v_tender_it, 'fin.avg_annual_turnover', 'fin.avg_annual_turnover',
        'Minimum average annual turnover of ₹5 Cr (last 3 FY)', 'Clause 4.2(a)', 18,
        '[DEMO TEXT] Bidder should have average annual turnover of at least INR 5.00 Crore over the last three financial years.',
        'gte', 50000000.00, 'INR', 3, 'average_annual', true, 0.94, false
    ),
    (
        v_tender_it, 'exp.similar_projects_count', 'exp.similar_projects_count',
        'Three similar software development projects', 'Clause 4.3', 21,
        '[DEMO TEXT] Bidder must have completed at least 3 similar IT system projects for government or PSU clients.',
        'gte', 3, 'count', 5, 'similar_sector', true, 0.90, true
    ),
    (
        v_tender_it, 'tech.iso_27001', 'tech.iso_27001',
        'Valid ISO 27001 certification', 'Clause 4.5', 22,
        '[DEMO TEXT] Valid ISO/IEC 27001 certification on date of bid submission.',
        'exists', NULL, NULL, NULL, NULL, true, 0.92, true
    )
    ON CONFLICT DO NOTHING;

    INSERT INTO public.organisations (id, name, state_code, is_demo)
    VALUES (v_org_id, 'ABC Technology Solutions Pvt Ltd (DEMO)', 'IN-MH', true)
    ON CONFLICT (id) DO NOTHING;

    INSERT INTO public.company_profiles (
        id, organisation_id, legal_name, primary_sector, sectors, state_code,
        currency_code, annual_turnover, avg_turnover_3y, years_experience,
        employee_count, govt_project_count, has_gst, has_pan, branch_states, is_demo
    ) VALUES (
        v_company_id, v_org_id, 'ABC Technology Solutions Pvt Ltd (DEMO)',
        'it_software', ARRAY['it_software', 'consultancy'], 'IN-MH',
        'INR', 80000000.00, 75000000.00, 7.0,
        65, 4, true, true, ARRAY['IN-MH'], true
    )
    ON CONFLICT (id) DO NOTHING;
END;
$$;
