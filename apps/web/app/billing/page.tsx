import type { Metadata } from "next";
import { fetchPlans } from "@/lib/api";

export const metadata: Metadata = {
  title: "Pricing & Plans",
};

export default async function BillingPage() {
  const { items } = await fetchPlans();

  return (
    <>
      <div className="page-header">
        <div>
          <h1>Proposed Launch Pricing</h1>
          <p className="lead">
            Built for Indian MSMEs, IT companies, and consultancies. Prices exclude applicable GST.
            Paid billing (Razorpay) activates in Milestone 5 once live verified sources are active.
          </p>
        </div>
      </div>

      <div className="grid-4">
        {items.map((plan) => (
          <article key={plan.code} className="card">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem" }}>
              <h2 style={{ margin: 0 }}>{plan.name}</h2>
              {plan.recommended ? <span className="badge badge-pass">Recommended</span> : null}
            </div>
            <div className="kpi-value" style={{ marginBlockStart: "0.75rem" }}>
              ₹{plan.monthly_price.toLocaleString("en-IN")}
              <span className="muted" style={{ fontSize: "0.9rem" }}>/mo</span>
            </div>
            <p className="hint" style={{ marginBlock: "0 1rem" }}>
              Annual: ₹{plan.annual_price.toLocaleString("en-IN")}/yr
            </p>
            <ul style={{ paddingInlineStart: "1.1rem", margin: 0, display: "grid", gap: "0.35rem", fontSize: "0.9rem" }}>
              <li>{String(plan.entitlements.company_profiles ?? 1)} company profile(s)</li>
              <li>{String(plan.entitlements.seats ?? 1)} team seat(s)</li>
              <li>{String(plan.entitlements.saved_tenders ?? 5)} saved tenders</li>
              <li>{String(plan.entitlements.ai_analyses_per_month ?? 0)} AI analyses / month</li>
            </ul>
          </article>
        ))}
      </div>

      <article className="card" style={{ marginBlockStart: "1.5rem" }}>
        <h3>Founding Member Offer (first 20 customers)</h3>
        <p className="muted" style={{ marginBlockEnd: 0 }}>
          <strong>₹9,999/year</strong> — sold strictly after corresponding AI extraction, matching,
          corrigendum monitoring, and permitted portal coverage are live and verified.
        </p>
      </article>
    </>
  );
}
