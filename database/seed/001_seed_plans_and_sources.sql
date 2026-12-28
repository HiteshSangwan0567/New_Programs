-- BidSutra Reference Seed 001: Safe for Production & Staging
-- Contains ONLY subscription plans, source access register metadata (all disabled pending review),
-- and standardised requirement taxonomy codes. Zero fake tenders or demo users.

INSERT INTO public.plans (code, name, currency_code, monthly_price, annual_price, entitlements, is_active) VALUES
    ('free', 'Free', 'INR', 0.00, 0.00,
     '{"company_profiles": 1, "seats": 1, "saved_tenders": 5, "ai_analyses_per_month": 0, "email_digest": false, "amendment_alerts": false}'::jsonb, true),
    ('starter', 'Starter', 'INR', 999.00, 9999.00,
     '{"company_profiles": 1, "seats": 1, "saved_tenders": 50, "ai_analyses_per_month": 10, "email_digest": true, "amendment_alerts": false}'::jsonb, true),
    ('professional', 'Professional', 'INR', 2499.00, 24999.00,
     '{"company_profiles": 2, "seats": 2, "saved_tenders": 250, "ai_analyses_per_month": 60, "email_digest": true, "amendment_alerts": true, "eligibility_engine": true, "bid_checklist": true}'::jsonb, true),
    ('team', 'Team', 'INR', 4999.00, 49999.00,
     '{"company_profiles": 10, "seats": 10, "saved_tenders": 1000, "ai_analyses_per_month": 200, "email_digest": true, "amendment_alerts": true, "eligibility_engine": true, "bid_checklist": true, "exports": true}'::jsonb, true)
ON CONFLICT (code) DO NOTHING;

INSERT INTO public.data_sources (
    code, name, official_url, country_code, region_code, access_method,
    terms_notes, auth_required, redistribution_status, docs_download_allowed,
    refresh_interval_minutes, compliance_status, is_enabled
) VALUES
    ('cppp', 'Central Public Procurement Portal (CPPP / eProcure)', 'https://eprocure.gov.in', 'IN', 'IN-CENTRAL',
     'pending_legal_review', 'Review CPPP terms before enabling automated ingestion; publishing authorities maintain authenticity.',
     false, 'unknown', false, 1440, 'pending_review', false),
    ('maharashtra', 'Maharashtra eTendering Portal', 'https://mahatenders.gov.in', 'IN', 'IN-MH',
     'pending_legal_review', 'Review Maharashtra eTender terms and permitted export options before enabling connector.',
     false, 'unknown', false, 1440, 'pending_review', false),
    ('gem', 'Government e-Marketplace (GeM)', 'https://gem.gov.in', 'IN', 'IN-CENTRAL',
     'planned_phase_2', 'Requires authorised/partnered access or licensed feed review.',
     false, 'unknown', false, 1440, 'planned', false),
    ('world_bank', 'World Bank Procurement', 'https://projects.worldbank.org/en/projects-operations/procurement', 'XX', 'GLOBAL',
     'planned_phase_3', 'Review official World Bank API & open data terms in Phase 3.',
     false, 'unknown', false, 1440, 'planned', false),
    ('adb', 'Asian Development Bank Procurement', 'https://www.adb.org/projects/tenders', 'XX', 'APAC',
     'planned_phase_3', 'Phase 3 international expansion target.',
     false, 'unknown', false, 1440, 'planned', false),
    ('ungm', 'United Nations Global Marketplace', 'https://www.ungm.org', 'XX', 'GLOBAL',
     'planned_phase_3', 'Phase 3 international expansion target.',
     false, 'unknown', false, 1440, 'planned', false)
ON CONFLICT (code) DO NOTHING;

INSERT INTO public.requirement_taxonomy (code, category, subcategory, label, default_is_mandatory, sector_tags) VALUES
    ('fin.avg_annual_turnover', 'financial', 'turnover', 'Minimum average annual turnover', true, ARRAY['it_software', 'consultancy', 'civil_infra']),
    ('fin.annual_turnover', 'financial', 'turnover', 'Minimum annual turnover (each year)', true, ARRAY['it_software', 'consultancy', 'civil_infra']),
    ('fin.consultancy_turnover', 'financial', 'turnover', 'Turnover from consultancy services', true, ARRAY['consultancy']),
    ('fin.net_worth', 'financial', 'net_worth', 'Positive / minimum net worth', true, ARRAY['it_software', 'consultancy', 'civil_infra']),
    ('fin.solvency', 'financial', 'solvency', 'Bank solvency certificate', false, ARRAY['civil_infra', 'it_software']),
    ('exp.similar_projects_count', 'experience', 'similar_work', 'Number of similar completed projects', true, ARRAY['it_software', 'consultancy', 'civil_infra']),
    ('exp.similar_project_value', 'experience', 'project_value', 'Minimum single/multiple similar project value', true, ARRAY['it_software', 'consultancy', 'civil_infra']),
    ('exp.govt_experience', 'experience', 'client_type', 'Prior government / PSU project experience', false, ARRAY['it_software', 'consultancy']),
    ('exp.years_operation', 'experience', 'vintage', 'Minimum years in operation', true, ARRAY['it_software', 'consultancy', 'civil_infra']),
    ('leg.incorporation', 'legal', 'registration', 'Certificate of incorporation / firm registration', true, ARRAY['it_software', 'consultancy', 'civil_infra']),
    ('leg.gst', 'legal', 'tax', 'Valid GST registration', true, ARRAY['it_software', 'consultancy', 'civil_infra']),
    ('leg.pan', 'legal', 'tax', 'Valid PAN card', true, ARRAY['it_software', 'consultancy', 'civil_infra']),
    ('tech.iso_9001', 'technical', 'certification', 'ISO 9001 Quality Management', false, ARRAY['it_software', 'consultancy']),
    ('tech.iso_27001', 'technical', 'certification', 'ISO 27001 Information Security', false, ARRAY['it_software']),
    ('tech.cmmi', 'technical', 'certification', 'CMMI maturity level certification', false, ARRAY['it_software']),
    ('tech.oem_maf', 'technical', 'authorization', 'OEM Manufacturer Authorization Form (MAF)', false, ARRAY['it_software']),
    ('hr.min_headcount', 'human_resources', 'team_size', 'Minimum full-time employee headcount', false, ARRAY['it_software', 'consultancy']),
    ('hr.key_experts', 'human_resources', 'experts', 'Key expert profiles / CVs', true, ARRAY['consultancy']),
    ('geo.state_office', 'geography', 'local_presence', 'Registered or branch office in state/region', false, ARRAY['it_software', 'consultancy', 'civil_infra']),
    ('ops.infrastructure', 'operational', 'facilities', 'Required delivery center / equipment / facility', false, ARRAY['it_software', 'civil_infra']),
    ('com.emd', 'commercial', 'security', 'Earnest Money Deposit (EMD)', true, ARRAY['it_software', 'consultancy', 'civil_infra']),
    ('com.tender_fee', 'commercial', 'fee', 'Non-refundable tender document fee', true, ARRAY['it_software', 'consultancy', 'civil_infra']),
    ('com.pbg', 'commercial', 'security', 'Performance Bank Guarantee (PBG)', true, ARRAY['it_software', 'consultancy', 'civil_infra']),
    ('cmp.non_blacklisting', 'compliance', 'declaration', 'Non-blacklisting / non-debarment affidavit', true, ARRAY['it_software', 'consultancy', 'civil_infra']),
    ('cmp.land_border', 'compliance', 'declaration', 'Rule 144(xi) / Land Border compliance declaration', false, ARRAY['it_software', 'consultancy', 'civil_infra'])
ON CONFLICT (code) DO NOTHING;
