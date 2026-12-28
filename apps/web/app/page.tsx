import Link from "next/link";

export default function HomePage() {
  return (
    <>
      <section className="hero">
        <div>
          <p className="muted" style={{ fontWeight: 700, letterSpacing: "0.04em", margin: 0 }}>
            DISCOVER · ANALYSE · QUALIFY · PREPARE
          </p>
          <h1>Every opportunity. Understood. Before the deadline.</h1>
          <p className="lead">
            BidSutra is an AI-powered tender intelligence and bid-readiness workspace for Indian
            IT vendors and PMU/PMC/DPR consultancies pursuing Maharashtra and Central Government
            contracts — grounded in page-linked evidence and deterministic eligibility gates.
          </p>
          <div className="cta-row">
            <Link href="/tenders" className="btn btn-primary">
              Explore demo tenders
            </Link>
            <Link href="/companies" className="btn">
              Set up company profile
            </Link>
          </div>
        </div>

        <article className="card" aria-label="Illustrative eligibility assessment example">
          <div style={{ display: "flex", justifyContent: "space-between", gap: "1rem", alignItems: "flex-start" }}>
            <div>
              <p className="muted" style={{ margin: 0, fontWeight: 600 }}>
                Illustrative output — not a real tender
              </p>
              <h2 style={{ marginBlockStart: "0.25rem", marginBlockEnd: "0.2rem" }}>
                IT System Development &amp; AMC
              </h2>
              <span className="mono muted">DEMO/MH/IT/2026/001 · ₹2.50 Cr</span>
            </div>
            <div style={{ textAlign: "end" }}>
              <div className="kpi-value" style={{ margin: 0 }}>
                82<span className="muted" style={{ fontSize: "1rem" }}>/100</span>
              </div>
              <span className="badge badge-review">▲ Review required</span>
            </div>
          </div>

          <hr style={{ border: 0, borderBlockStart: "1px solid var(--border-subtle)", marginBlock: "1rem" }} />

          <ul style={{ listStyle: "none", padding: 0, margin: 0, display: "grid", gap: "0.65rem" }}>
            <li style={{ display: "flex", justifyContent: "space-between", gap: "0.5rem" }}>
              <span>Avg. turnover ≥ ₹5 Cr <span className="muted mono">(p.18)</span></span>
              <span className="badge badge-pass">✓ PASS</span>
            </li>
            <li style={{ display: "flex", justifyContent: "space-between", gap: "0.5rem" }}>
              <span>3 similar govt projects <span className="muted mono">(p.21)</span></span>
              <span className="badge badge-review">▲ REVIEW</span>
            </li>
            <li style={{ display: "flex", justifyContent: "space-between", gap: "0.5rem" }}>
              <span>ISO 27001 valid on bid date <span className="muted mono">(p.22)</span></span>
              <span className="badge badge-review">▲ EXPIRING</span>
            </li>
            <li style={{ display: "flex", justifyContent: "space-between", gap: "0.5rem" }}>
              <span>GST registration <span className="muted mono">(p.12)</span></span>
              <span className="badge badge-pass">✓ PASS</span>
            </li>
          </ul>

          <p className="hint" style={{ marginBlock: "1rem 0" }}>
            Hard-gate rule: mandatory FAIL overrides weighted score. Always confirm on the official
            portal document.
          </p>
        </article>
      </section>

      <section style={{ marginBlockStart: "1rem" }}>
        <h2>Why teams use an intelligence layer over a tender list</h2>
        <div className="grid-3">
          <article className="card">
            <h3>Evidence-backed extraction</h3>
            <p className="muted">
              Structured JSON for turnover, EMD, deadlines, and clauses — every critical field tied
              to its source page and verbatim text. Missing values stay null.
            </p>
          </article>
          <article className="card">
            <h3>Deterministic eligibility gates</h3>
            <p className="muted">
              LLMs assist extraction; a transparent rules engine evaluates PASS, FAIL, UNKNOWN, and
              REVIEW so a high keyword score never hides a disqualifier.
            </p>
          </article>
          <article className="card">
            <h3>Change &amp; deadline tracking</h3>
            <p className="muted">
              Versioned corrigenda detection flags shifted dates and EMD changes with automatic
              compliance checklists and expiry warnings.
            </p>
          </article>
        </div>
      </section>
    </>
  );
}
