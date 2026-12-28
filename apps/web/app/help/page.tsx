import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "Help Centre",
};

export default function HelpPage() {
  return (
    <>
      <div className="page-header">
        <div>
          <h1>Help Centre</h1>
          <p className="lead">
            Quick guidance for onboarding your company profile, reviewing eligibility evidence, and
            tracking tender amendments safely.
          </p>
        </div>
      </div>

      <div className="grid-2">
        <article className="card">
          <h2>Getting Started</h2>
          <ol style={{ paddingInlineStart: "1.2rem", display: "grid", gap: "0.45rem" }}>
            <li>Create your organisation and complete your <Link href="/companies">Company Profile</Link>.</li>
            <li>Search active opportunities in <Link href="/tenders">Tender Discovery</Link> using phrases and exclusions.</li>
            <li>Run eligibility matching in <Link href="/matches">Matches</Link> — hard FAIL gates always override high scores.</li>
            <li>Save shortlisted tenders to generate an actionable checklist in <Link href="/saved">Bid Readiness</Link>.</li>
          </ol>
        </article>
        <article className="card">
          <h2>Understanding Status Badges</h2>
          <ul style={{ paddingInlineStart: "1.2rem", display: "grid", gap: "0.45rem" }}>
            <li><strong>PASS:</strong> Verified evidence satisfies the requirement threshold.</li>
            <li><strong>FAIL:</strong> Known mandatory gap — overrides the weighted score.</li>
            <li><strong>UNKNOWN:</strong> Missing company evidence or unverified tender value.</li>
            <li><strong>REVIEW:</strong> Ambiguous clause or currency/period nuance requiring human review.</li>
          </ul>
        </article>
      </div>
    </>
  );
}
