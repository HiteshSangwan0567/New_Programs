import type { Metadata } from "next";
import Link from "next/link";
import { fetchTenders } from "@/lib/api";
import { formatDate, formatINR, regionLabel, sectorLabel } from "@/lib/format";

export const metadata: Metadata = {
  title: "Dashboard",
};

export default async function DashboardPage() {
  const { items, liveApi } = await fetchTenders({ include_demo: "true" });
  const amendedCount = items.filter((t) => t.amendment_count > 0).length;
  const unverifiedEmd = items.filter((t) => t.emd_amount === null).length;

  return (
    <>
      <div className="page-header">
        <div>
          <h1>BidSutra Workspace</h1>
          <p className="lead">
            Morning intelligence brief for IT &amp; Consultancy opportunities across Maharashtra and
            Central Government (CPPP).
          </p>
        </div>
        <span className={liveApi ? "badge badge-pass" : "badge badge-review"}>
          {liveApi ? "● API connected (in-memory demo)" : "▲ Offline preview data"}
        </span>
      </div>

      <section className="grid-4" aria-label="Workspace metrics">
        <article className="card">
          <div className="kpi-label">Active Demo Tenders</div>
          <div className="kpi-value">{items.length}</div>
          <div className="hint">Labelled is_demo = true</div>
        </article>
        <article className="card">
          <div className="kpi-label">Corrigenda Detected</div>
          <div className="kpi-value">{amendedCount}</div>
          <div className="hint">Clause / date / EMD diffs</div>
        </article>
        <article className="card">
          <div className="kpi-label">Unverified Financial Fields</div>
          <div className="kpi-value">{unverifiedEmd}</div>
          <div className="hint">Never inferred when absent</div>
        </article>
        <article className="card">
          <div className="kpi-label">Live Portal Connectors</div>
          <div className="kpi-value">0 / 2</div>
          <div className="hint">Pending terms review</div>
        </article>
      </section>

      <section style={{ marginBlockStart: "1.75rem" }} className="grid-2">
        <article className="card">
          <h2>Upcoming Submission Deadlines</h2>
          <ul style={{ listStyle: "none", padding: 0, margin: 0, display: "grid", gap: "0.85rem" }}>
            {items.slice(0, 4).map((t) => (
              <li
                key={t.id}
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  gap: "1rem",
                  borderBlockEnd: "1px solid var(--border-subtle)",
                  paddingBlockEnd: "0.7rem",
                }}
              >
                <div>
                  <Link href={`/tenders/${t.id}`} style={{ fontWeight: 600 }}>
                    {t.title}
                  </Link>
                  <div className="hint">
                    {sectorLabel(t.sector)} · {regionLabel(t.region_code)} ·{" "}
                    <span className="mono">{formatINR(t.estimated_value, t.currency_code)}</span>
                  </div>
                </div>
                <div className="mono" style={{ fontSize: "0.85rem", whiteSpace: "nowrap" }}>
                  {formatDate(t.submission_deadline_at)}
                </div>
              </li>
            ))}
          </ul>
          <div className="cta-row">
            <Link href="/tenders" className="btn btn-primary">
              Search all tenders
            </Link>
          </div>
        </article>

        <article className="card">
          <h2>Next Actions</h2>
          <ul style={{ paddingInlineStart: "1.2rem", margin: 0, display: "grid", gap: "0.65rem" }}>
            <li>
              <Link href="/companies">Complete Company Intelligence Profile</Link> — record 3-FY
              turnover, consultancy turnover, past work orders, and ISO expiry dates.
            </li>
            <li>
              <Link href="/matches">Review Eligibility Matching</Link> — inspect why mandatory
              pass/fail gates override weighted scores.
            </li>
            <li>
              <Link href="/data-sources">Review Portal Compliance Register</Link> — verify CPPP and
              Maharashtra eTender access terms before enabling connectors.
            </li>
            <li>
              <Link href="/saved">Open Bid-Readiness Checklists</Link> — assign clause tasks and
              track submission readiness.
            </li>
          </ul>
        </article>
      </section>
    </>
  );
}
