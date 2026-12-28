import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Eligibility Matches",
};

const DEMO_MATCHES = [
  {
    title: "[DEMO] IT System Development and 24-Month Maintenance",
    score: 82,
    decision: "HUMAN_REVIEW_REQUIRED",
    badgeClass: "badge-review",
    badgeLabel: "▲ Review required",
    reason:
      "Mandatory ₹5 Cr turnover & GST passed; confirm similar-project scope (p.21) and ISO 27001 renewal (expires in 14 days).",
  },
  {
    title: "[DEMO] Project Management Unit (PMU) Advisory Services",
    score: 48,
    decision: "HUMAN_REVIEW_REQUIRED",
    badgeClass: "badge-review",
    badgeLabel: "▲ Review required",
    reason:
      "Consultancy-specific turnover missing — total company turnover alone cannot pass PMU criteria (ITC 5.1, p.14).",
  },
  {
    title: "[DEMO] Cloud Security Audit & SOC Monitoring Services",
    score: 75,
    decision: "NOT_ELIGIBLE_ON_KNOWN_CRITERIA",
    badgeClass: "badge-fail",
    badgeLabel: "✕ Hard-gate fail",
    reason:
      "Weighted score is 75/100 due to sector, ISO 9001, and Maharashtra match, but mandatory ₹15 Cr avg turnover fails against ₹7.5 Cr profile.",
  },
];

export default function MatchesPage() {
  return (
    <>
      <div className="page-header">
        <div>
          <h1>Eligibility Matching</h1>
          <p className="lead">
            Hard mandatory <span className="mono">FAIL</span> gates always override the 100-point
            weighted compatibility score. Indicative only — never legal eligibility confirmation.
          </p>
        </div>
      </div>

      <div style={{ display: "grid", gap: "1rem" }}>
        {DEMO_MATCHES.map((m) => (
          <article key={m.title} className="card">
            <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", gap: "1rem", alignItems: "flex-start" }}>
              <div>
                <h2 style={{ marginBlockEnd: "0.35rem" }}>{m.title}</h2>
                <span className={`badge ${m.badgeClass}`}>{m.badgeLabel}</span>{" "}
                <span className="mono muted">{m.decision}</span>
              </div>
              <div style={{ textAlign: "end" }}>
                <div className="kpi-value" style={{ margin: 0 }}>
                  {m.score}<span className="muted" style={{ fontSize: "0.95rem" }}>/100</span>
                </div>
                <span className="hint">Indicative score</span>
              </div>
            </div>
            <p className="muted" style={{ marginBlock: "0.8rem 0" }}>{m.reason}</p>
          </article>
        ))}
      </div>

      <p className="hint" style={{ marginBlockStart: "1.25rem" }}>
        Live per-company matching API: <span className="mono">POST /api/v1/companies/&#123;id&#125;/match</span>{" "}
        and audited override endpoint{" "}
        <span className="mono">PATCH /api/v1/assessments/&#123;id&#125;/evidence/&#123;req_id&#125;/override</span>.
      </p>
    </>
  );
}
