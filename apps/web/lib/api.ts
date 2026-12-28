export interface TenderSummary {
  id: string;
  title: string;
  reference_no: string | null;
  buyer_name: string;
  source_code: string;
  official_url: string;
  sector: string;
  procurement_type: string;
  country_code: string;
  region_code: string;
  currency_code: string;
  estimated_value: number | null;
  emd_amount: number | null;
  tender_fee: number | null;
  published_at: string | null;
  pre_bid_at?: string | null;
  submission_deadline_at: string | null;
  status: string;
  quality_score: number;
  verification_status: string;
  last_verified_at: string | null;
  is_demo: boolean;
  amendment_count: number;
}

export interface TenderRequirement {
  id: string;
  taxonomy_code: string;
  title: string;
  is_mandatory: boolean;
  clause_ref?: string;
  evidence_page?: number;
  verbatim_text?: string;
  needs_review?: boolean;
}

export interface TenderDetail extends TenderSummary {
  description: string | null;
  requirements_gated: boolean;
  requirements_count: number;
  requirements: TenderRequirement[];
  events: Array<{
    id: string;
    event_type: string;
    summary: string;
    old_value?: unknown;
    new_value?: unknown;
    source_page?: number;
    detected_at: string;
  }>;
  disclaimer: string;
}

export interface BillingPlan {
  code: string;
  name: string;
  currency_code: string;
  monthly_price: number;
  annual_price: number;
  recommended?: boolean;
  entitlements: Record<string, boolean | number>;
}

const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://localhost:8000/api/v1";

/** Safe server-side fallback ONLY for offline static builds/previews; every row stays tagged is_demo: true. */
export const OFFLINE_DEMO_TENDERS: TenderDetail[] = [
  {
    id: "00000000-0000-4000-8000-000000000201",
    title: "[DEMO] IT System Development and 24-Month Maintenance",
    reference_no: "DEMO/MH/IT/2026/001",
    buyer_name: "Example State IT Department (DEMO)",
    source_code: "maharashtra",
    official_url: "https://mahatenders.gov.in",
    description:
      "Illustrative sample RFP for citizen portal development, cloud deployment, API integration, and 24 months AMC.",
    sector: "it_software",
    procurement_type: "services",
    country_code: "IN",
    region_code: "IN-MH",
    currency_code: "INR",
    estimated_value: 25_000_000,
    emd_amount: 500_000,
    tender_fee: 5_000,
    published_at: "2026-12-23T00:00:00Z",
    pre_bid_at: "2027-01-03T10:00:00Z",
    submission_deadline_at: "2027-01-15T17:00:00Z",
    status: "active",
    quality_score: 0,
    verification_status: "demo",
    last_verified_at: null,
    is_demo: true,
    amendment_count: 2,
    requirements_gated: true,
    requirements_count: 5,
    requirements: [],
    events: [],
    disclaimer: "Illustrative demo record. Official tender documents prevail.",
  },
  {
    id: "00000000-0000-4000-8000-000000000202",
    title: "[DEMO] Project Management Unit (PMU) Advisory Services",
    reference_no: "DEMO/CPPP/PMU/2026/002",
    buyer_name: "Example Central Mission Directorate (DEMO)",
    source_code: "cppp",
    official_url: "https://eprocure.gov.in",
    description: "Illustrative consultancy RFP for a 6-member PMU supporting digital governance rollout.",
    sector: "consultancy",
    procurement_type: "consultancy",
    country_code: "IN",
    region_code: "IN-CENTRAL",
    currency_code: "INR",
    estimated_value: 18_000_000,
    emd_amount: null,
    tender_fee: null,
    published_at: "2026-12-25T00:00:00Z",
    pre_bid_at: "2027-01-05T11:00:00Z",
    submission_deadline_at: "2027-01-11T17:00:00Z",
    status: "active",
    quality_score: 0,
    verification_status: "demo",
    last_verified_at: null,
    is_demo: true,
    amendment_count: 0,
    requirements_gated: true,
    requirements_count: 2,
    requirements: [],
    events: [],
    disclaimer: "Illustrative demo record. Official tender documents prevail.",
  },
  {
    id: "00000000-0000-4000-8000-000000000203",
    title: "[DEMO] Cloud Security Audit & SOC Monitoring Services",
    reference_no: "DEMO/MH/CYB/2026/003",
    buyer_name: "Example Municipal Corporation (DEMO)",
    source_code: "maharashtra",
    official_url: "https://mahatenders.gov.in",
    description: "Illustrative RFP for VAPT, ISO 27001 readiness, and continuous SOC monitoring.",
    sector: "it_software",
    procurement_type: "services",
    country_code: "IN",
    region_code: "IN-MH",
    currency_code: "INR",
    estimated_value: 12_000_000,
    emd_amount: 240_000,
    tender_fee: 2_500,
    published_at: "2026-12-26T00:00:00Z",
    pre_bid_at: "2027-01-01T10:00:00Z",
    submission_deadline_at: "2027-01-07T17:00:00Z",
    status: "active",
    quality_score: 0,
    verification_status: "demo",
    last_verified_at: null,
    is_demo: true,
    amendment_count: 0,
    requirements_gated: true,
    requirements_count: 3,
    requirements: [],
    events: [],
    disclaimer: "Illustrative demo record. Official tender documents prevail.",
  },
];

export const OFFLINE_PLANS: BillingPlan[] = [
  {
    code: "free",
    name: "Free",
    currency_code: "INR",
    monthly_price: 0,
    annual_price: 0,
    entitlements: { company_profiles: 1, seats: 1, saved_tenders: 5, ai_analyses_per_month: 0 },
  },
  {
    code: "starter",
    name: "Starter",
    currency_code: "INR",
    monthly_price: 999,
    annual_price: 9999,
    entitlements: { company_profiles: 1, seats: 1, saved_tenders: 50, ai_analyses_per_month: 10 },
  },
  {
    code: "professional",
    name: "Professional",
    currency_code: "INR",
    monthly_price: 2499,
    annual_price: 24999,
    recommended: true,
    entitlements: { company_profiles: 2, seats: 2, saved_tenders: 250, ai_analyses_per_month: 60 },
  },
  {
    code: "team",
    name: "Team",
    currency_code: "INR",
    monthly_price: 4999,
    annual_price: 49999,
    entitlements: { company_profiles: 10, seats: 10, saved_tenders: 1000, ai_analyses_per_month: 200 },
  },
];

export async function fetchTenders(params: Record<string, string | undefined>): Promise<{
  items: TenderSummary[];
  total: number;
  liveApi: boolean;
}> {
  const query = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v) query.set(k, v);
  }
  try {
    const res = await fetch(`${API_BASE}/tenders?${query.toString()}`, {
      cache: "no-store",
    });
    if (!res.ok) throw new Error(`API ${res.status}`);
    const data = await res.json();
    return { items: data.items, total: data.total, liveApi: true };
  } catch {
    let items = [...OFFLINE_DEMO_TENDERS];
    if (params.sector) items = items.filter((t) => t.sector === params.sector);
    if (params.state) items = items.filter((t) => t.region_code === params.state);
    if (params.q) {
      const q = params.q.replaceAll('"', "").toLowerCase();
      items = items.filter((t) =>
        `${t.title} ${t.reference_no ?? ""} ${t.buyer_name}`.toLowerCase().includes(q)
      );
    }
    return { items, total: items.length, liveApi: false };
  }
}

export async function fetchTenderDetail(id: string): Promise<{
  tender: TenderDetail | null;
  liveApi: boolean;
}> {
  try {
    const res = await fetch(`${API_BASE}/tenders/${encodeURIComponent(id)}`, {
      cache: "no-store",
    });
    if (res.status === 404) return { tender: null, liveApi: true };
    if (!res.ok) throw new Error(`API ${res.status}`);
    return { tender: await res.json(), liveApi: true };
  } catch {
    const fallback = OFFLINE_DEMO_TENDERS.find((t) => t.id === id) ?? null;
    return { tender: fallback, liveApi: false };
  }
}

export async function fetchPlans(): Promise<{ items: BillingPlan[]; liveApi: boolean }> {
  try {
    const res = await fetch(`${API_BASE}/billing/plans`, { cache: "no-store" });
    if (!res.ok) throw new Error(`API ${res.status}`);
    const data = await res.json();
    return { items: data.items, liveApi: true };
  } catch {
    return { items: OFFLINE_PLANS, liveApi: false };
  }
}

export { API_BASE };
