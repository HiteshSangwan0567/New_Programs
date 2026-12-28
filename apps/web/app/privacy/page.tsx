import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Privacy Policy (Draft)",
};

export default function PrivacyPage() {
  return (
    <>
      <div className="page-header">
        <div>
          <h1>Privacy Policy</h1>
          <p className="lead">
            Draft policy aligned toward the Digital Personal Data Protection Act, 2023 and DPDP
            Rules, 2025. Legal counsel review required before commercial launch.
          </p>
        </div>
        <span className="badge badge-review">DRAFT</span>
      </div>

      <div className="grid-2">
        <article className="card">
          <h2>Data We Process</h2>
          <ul style={{ paddingInlineStart: "1.2rem", display: "grid", gap: "0.45rem" }}>
            <li>Account identity: name, business email, auth ID, and organisation role.</li>
            <li>Company profile: legal name, turnover, experience, certifications, masked tax IDs.</li>
            <li>Private vault documents stored strictly under tenant-scoped prefixes.</li>
            <li>Subscription metadata, webhook event IDs, notification prefs, and audit logs.</li>
          </ul>
        </article>
        <article className="card">
          <h2>Your Controls &amp; Rights</h2>
          <ul style={{ paddingInlineStart: "1.2rem", display: "grid", gap: "0.45rem" }}>
            <li>Row-Level Security isolates every tenant across 30/30 PostgreSQL tables.</li>
            <li>Company documents are never exposed via public bucket URLs.</li>
            <li>Access, correction, export, and deletion requests supported prior to paid beta.</li>
            <li>BidSutra never sells customer data or shares private evidence across organisations.</li>
          </ul>
        </article>
      </div>
    </>
  );
}
