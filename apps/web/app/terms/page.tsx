import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Terms of Service (Draft)",
};

export default function TermsPage() {
  return (
    <>
      <div className="page-header">
        <div>
          <h1>Terms of Service</h1>
          <p className="lead">
            Draft service terms covering independent status, procurement disclaimers, and
            subscription billing. Final review by legal counsel required prior to launch.
          </p>
        </div>
        <span className="badge badge-review">DRAFT</span>
      </div>

      <div className="grid-2">
        <article className="card">
          <h2>Independent Procurement Disclaimers</h2>
          <ul style={{ paddingInlineStart: "1.2rem", display: "grid", gap: "0.45rem" }}>
            <li>BidSutra is an independent private SaaS and is not a government portal.</li>
            <li>Official tender documents always prevail over extracted summaries.</li>
            <li>AI extraction and eligibility matching are indicative only — not legal advice.</li>
            <li>BidSutra does not guarantee awards or submit bids on your behalf.</li>
          </ul>
        </article>
        <article className="card">
          <h2>Coverage &amp; Billing</h2>
          <ul style={{ paddingInlineStart: "1.2rem", display: "grid", gap: "0.45rem" }}>
            <li>Source connectors remain disabled until portal terms review is signed off.</li>
            <li>Launch prices exclude applicable GST; quotas are enforced server-side.</li>
            <li>Payments are reconciled exclusively via HMAC-verified gateway webhooks.</li>
            <li>Redistribution or resale of bulk tender feeds is prohibited.</li>
          </ul>
        </article>
      </div>
    </>
  );
}
