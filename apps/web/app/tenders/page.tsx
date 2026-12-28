import type { Metadata } from "next";
import Link from "next/link";
import { fetchTenders } from "@/lib/api";
import { formatDate, formatINR, regionLabel, sectorLabel } from "@/lib/format";

export const metadata: Metadata = {
  title: "Tender Search",
};

interface TendersPageProps {
  searchParams: Promise<{
    q?: string;
    exclude?: string;
    sector?: string;
    state?: string;
    sort?: string;
  }>;
}

export default async function TendersPage({ searchParams }: TendersPageProps) {
  const params = await searchParams;
  const { items, total, liveApi } = await fetchTenders({
    q: params.q,
    exclude: params.exclude,
    sector: params.sector,
    state: params.state,
    sort: params.sort,
    include_demo: "true",
  });

  return (
    <>
      <div className="page-header">
        <div>
          <h1>Tender Discovery</h1>
          <p className="lead">
            Exact phrase (&quot;PMU&quot;), exclusions (-hardware), and provenance-backed records for
            IT &amp; Consultancy.
          </p>
        </div>
        <span className={liveApi ? "badge badge-pass" : "badge badge-review"}>
          {liveApi ? "● FastAPI live" : "▲ Offline demo fallback"}
        </span>
      </div>

      <section className="card" style={{ marginBlockEnd: "1.5rem" }}>
        <search>
          <form method="GET" action="/tenders" className="filter-form" aria-label="Filter tenders">
            <div className="field">
              <label htmlFor="tender-q">Keywords / exact phrase</label>
              <input
                id="tender-q"
                name="q"
                type="search"
                defaultValue={params.q ?? ""}
                placeholder='e.g. "PMU" or cloud'
                autoCorrect="off"
                autoCapitalize="none"
                spellCheck={false}
              />
            </div>

            <div className="field">
              <label htmlFor="tender-exclude">Exclude terms</label>
              <input
                id="tender-exclude"
                name="exclude"
                type="text"
                defaultValue={params.exclude ?? ""}
                placeholder="e.g. ERP hardware"
                autoCorrect="off"
                autoCapitalize="none"
                spellCheck={false}
              />
            </div>

            <div className="field">
              <label htmlFor="tender-sector">Sector</label>
              <select id="tender-sector" name="sector" defaultValue={params.sector ?? ""}>
                <option value="">All v1 sectors</option>
                <option value="it_software">IT &amp; Software</option>
                <option value="consultancy">Consultancy (PMU / PMC / DPR)</option>
              </select>
            </div>

            <div className="field">
              <label htmlFor="tender-state">Geography</label>
              <select id="tender-state" name="state" defaultValue={params.state ?? ""}>
                <option value="">Maharashtra + Central</option>
                <option value="IN-MH">Maharashtra</option>
                <option value="IN-CENTRAL">Central Govt (CPPP)</option>
              </select>
            </div>

            <div className="field">
              <label htmlFor="tender-sort">Sort by</label>
              <select id="tender-sort" name="sort" defaultValue={params.sort ?? "deadline_asc"}>
                <option value="deadline_asc">Closing soonest</option>
                <option value="value_desc">Highest estimated value</option>
                <option value="published_desc">Recently published</option>
              </select>
            </div>

            <div style={{ display: "flex", gap: "0.5rem" }}>
              <button type="submit" className="btn btn-primary" style={{ inlineSize: "100%" }}>
                Apply filters
              </button>
            </div>
          </form>
        </search>
      </section>

      <div
        tabIndex={0}
        role="region"
        aria-labelledby="tenders-table-caption"
        className="table-wrapper"
      >
        <table className="data-table">
          <caption id="tenders-table-caption">
            Showing {items.length} of {total} tender record(s) — illustrative demo records until
            connectors are approved.
          </caption>
          <thead>
            <tr>
              <th scope="col">Tender &amp; Reference</th>
              <th scope="col">Buyer &amp; Region</th>
              <th scope="col">Sector</th>
              <th scope="col">Est. Value / EMD</th>
              <th scope="col">Deadline</th>
              <th scope="col">Status</th>
            </tr>
          </thead>
          <tbody>
            {items.length === 0 ? (
              <tr>
                <td colSpan={6} style={{ padding: "1.5rem", textAlign: "center" }}>
                  No tenders matched your filters. Try clearing keywords or sector filters.
                </td>
              </tr>
            ) : (
              items.map((t) => (
                <tr key={t.id}>
                  <th scope="row">
                    <Link href={`/tenders/${t.id}`}>{t.title}</Link>
                    <div className="hint mono">{t.reference_no ?? "No ref no"}</div>
                  </th>
                  <td data-label="Buyer & Region">
                    <div>{t.buyer_name}</div>
                    <div className="hint">{regionLabel(t.region_code)}</div>
                  </td>
                  <td data-label="Sector">{sectorLabel(t.sector)}</td>
                  <td data-label="Est. Value / EMD" className="mono">
                    <div>{formatINR(t.estimated_value, t.currency_code)}</div>
                    <div className="hint">EMD: {formatINR(t.emd_amount, t.currency_code)}</div>
                  </td>
                  <td data-label="Deadline" className="mono">
                    {formatDate(t.submission_deadline_at)}
                    {t.amendment_count > 0 ? (
                      <div>
                        <span className="badge badge-review">▲ {t.amendment_count} update(s)</span>
                      </div>
                    ) : null}
                  </td>
                  <td data-label="Status">
                    <span className="badge badge-unknown">
                      {t.is_demo ? "DEMO" : t.verification_status.toUpperCase()}
                    </span>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </>
  );
}
