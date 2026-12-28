import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { fetchTenderDetail } from "@/lib/api";
import { formatDate, formatINR, regionLabel, sectorLabel } from "@/lib/format";

export const metadata: Metadata = {
  title: "Tender Detail",
};

interface TenderDetailPageProps {
  params: Promise<{ id: string }>;
}

export default async function TenderDetailPage({ params }: TenderDetailPageProps) {
  const { id } = await params;
  const { tender, liveApi } = await fetchTenderDetail(id);
  if (!tender) {
    notFound();
  }

  return (
    <>
      <p className="muted" style={{ marginBlockStart: 0 }}>
        <Link href="/tenders">← Back to Tender Discovery</Link>
      </p>

      <div className="page-header">
        <div>
          <span className="badge badge-unknown" style={{ marginBlockEnd: "0.5rem" }}>
            {tender.is_demo ? "DEMO RECORD — NOT REAL" : tender.verification_status.toUpperCase()}
          </span>
          <h1>{tender.title}</h1>
          <p className="lead">
            {tender.buyer_name} · <span className="mono">{tender.reference_no ?? "No ref"}</span> ·{" "}
            {regionLabel(tender.region_code)} · {sectorLabel(tender.sector)}
          </p>
        </div>
        <a
          href={tender.official_url}
          target="_blank"
          rel="noopener noreferrer"
          className="btn btn-primary"
        >
          Open official source ↗
        </a>
      </div>

      <section className="grid-4" aria-label="Financial exposure and timeline" style={{ marginBlockEnd: "1.5rem" }}>
        <article className="card">
          <div className="kpi-label">Estimated Value</div>
          <div className="kpi-value" style={{ fontSize: "1.35rem" }}>
            {formatINR(tender.estimated_value, tender.currency_code)}
          </div>
        </article>
        <article className="card">
          <div className="kpi-label">EMD Amount</div>
          <div className="kpi-value" style={{ fontSize: "1.35rem" }}>
            {formatINR(tender.emd_amount, tender.currency_code)}
          </div>
        </article>
        <article className="card">
          <div className="kpi-label">Tender Fee</div>
          <div className="kpi-value" style={{ fontSize: "1.35rem" }}>
            {formatINR(tender.tender_fee, tender.currency_code)}
          </div>
        </article>
        <article className="card">
          <div className="kpi-label">Submission Deadline</div>
          <div className="kpi-value" style={{ fontSize: "1.35rem" }}>
            {formatDate(tender.submission_deadline_at)}
          </div>
        </article>
      </section>

      <div className="grid-2">
        <article className="card">
          <h2>Summary &amp; Provenance</h2>
          <p>{tender.description}</p>
          <dl style={{ display: "grid", gridTemplateColumns: "auto 1fr", gap: "0.45rem 1rem", marginBlockEnd: 0 }}>
            <dt className="muted" style={{ fontWeight: 600 }}>Source portal</dt>
            <dd className="mono" style={{ margin: 0 }}>{tender.source_code}</dd>
            <dt className="muted" style={{ fontWeight: 600 }}>Published</dt>
            <dd className="mono" style={{ margin: 0 }}>{formatDate(tender.published_at)}</dd>
            <dt className="muted" style={{ fontWeight: 600 }}>Pre-bid date</dt>
            <dd className="mono" style={{ margin: 0 }}>{formatDate(tender.pre_bid_at)}</dd>
            <dt className="muted" style={{ fontWeight: 600 }}>Data mode</dt>
            <dd style={{ margin: 0 }}>{liveApi ? "FastAPI live response" : "Offline demo fallback"}</dd>
          </dl>
        </article>

        <article className="card">
          <h2>Extracted Requirements &amp; Evidence</h2>
          {tender.requirements_gated ? (
            <>
              <p className="muted">
                <strong>{tender.requirements_count}</strong> structured requirement(s) available
                for this record. Full clause text, page references, and eligibility matching require
                an authenticated workspace session (`Authorization: Bearer &lt;JWT&gt;` on{" "}
                <span className="mono">GET /api/v1/tenders/&#123;id&#125;</span>).
              </p>
              <div className="cta-row">
                <Link href="/matches" className="btn">
                  View eligibility logic
                </Link>
              </div>
            </>
          ) : (
            <ul style={{ listStyle: "none", padding: 0, margin: 0, display: "grid", gap: "0.75rem" }}>
              {tender.requirements.map((req) => (
                <li key={req.id} style={{ borderBlockEnd: "1px solid var(--border-subtle)", paddingBlockEnd: "0.6rem" }}>
                  <strong>{req.title}</strong>{" "}
                  {req.evidence_page ? <span className="mono muted">(p.{req.evidence_page})</span> : null}
                  <div className="hint">{req.verbatim_text}</div>
                </li>
              ))}
            </ul>
          )}
        </article>
      </div>
    </>
  );
}
