import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Security & Privacy",
};

export default function SecurityPage() {
  return (
    <>
      <div className="page-header">
        <div>
          <h1>Security &amp; Privacy</h1>
          <p className="lead">
            BidSutra processes commercially sensitive bid evidence. Tenant isolation, private
            document access, and DPDP Act, 2023 / Rules 2025 readiness are built into the schema.
          </p>
        </div>
      </div>

      <div className="grid-2">
        <article className="card">
          <h2>Tenant &amp; Storage Isolation</h2>
          <ul style={{ paddingInlineStart: "1.2rem", display: "grid", gap: "0.45rem" }}>
            <li>Row-Level Security (RLS) enabled on 30/30 PostgreSQL tables and verified in CI.</li>
            <li>Company documents stored privately under org/company prefixes; signed URLs only.</li>
            <li>Platform admin rights read strictly from DB records, never JWT claims.</li>
            <li>Audit logging on document access, eligibility overrides, and admin actions.</li>
          </ul>
        </article>
        <article className="card">
          <h2>Payments, AI &amp; DPDP Readiness</h2>
          <ul style={{ paddingInlineStart: "1.2rem", display: "grid", gap: "0.45rem" }}>
            <li>Razorpay webhooks verified with constant-time HMAC-SHA256 &amp; replay dedup.</li>
            <li>Tender PDFs treated strictly as untrusted data; outputs validated against JSON Schema.</li>
            <li>Server-side plan pricing — client-supplied amounts are never trusted.</li>
            <li>Privacy Policy, Terms, and self-service data deletion required prior to paid beta.</li>
          </ul>
        </article>
      </div>
    </>
  );
}
