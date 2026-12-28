import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Admin Console",
};

const ADMIN_ENDPOINTS = [
  { method: "GET", path: "/api/v1/admin/sources/status", purpose: "Connector enablement, compliance status, failure counters" },
  { method: "POST", path: "/api/v1/admin/sources/{code}/trigger", purpose: "Enqueue compliant run (returns 409 for disabled sources)" },
  { method: "GET", path: "/api/v1/admin/ingestion-runs", purpose: "Audit insert/update/unchanged counts and errors" },
  { method: "GET", path: "/api/v1/admin/dedup-review", purpose: "Review uncertain canonical duplicate groups" },
  { method: "POST", path: "/api/v1/admin/dedup-review/{group_id}/resolve", purpose: "Confirm merge or split with mandatory audit note" },
];

export default function AdminPage() {
  return (
    <>
      <div className="page-header">
        <div>
          <h1>Operator Admin Console</h1>
          <p className="lead">
            Strictly gated to verified <span className="mono">is_platform_admin = true</span>{" "}
            database accounts (never read from JWT claims or writable by clients).
          </p>
        </div>
        <span className="badge badge-review">Auth UI pending Supabase</span>
      </div>

      <div tabIndex={0} role="region" aria-labelledby="admin-endpoints-caption" className="table-wrapper" style={{ marginBlockEnd: "1.5rem" }}>
        <table className="data-table">
          <caption id="admin-endpoints-caption">Live Milestone 3 Admin API endpoints</caption>
          <thead>
            <tr>
              <th scope="col">Method</th>
              <th scope="col">Endpoint</th>
              <th scope="col">Purpose</th>
            </tr>
          </thead>
          <tbody>
            {ADMIN_ENDPOINTS.map((ep) => (
              <tr key={ep.path}>
                <th scope="row" className="mono">{ep.method}</th>
                <td data-label="Endpoint" className="mono">{ep.path}</td>
                <td data-label="Purpose">{ep.purpose}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <article className="card">
        <h2>Permitted Manual JSON Import</h2>
        <p className="muted">
          Until CPPP and Maharashtra eTender terms reviews complete, operators can validate and
          dry-run import permitted exports using:
        </p>
        <pre
          className="mono"
          style={{
            background: "var(--bg-subtle)",
            padding: "0.85rem 1rem",
            borderRadius: "var(--radius-sm)",
            overflowX: "auto",
            margin: 0,
            fontSize: "0.85rem",
          }}
        >
          python3 scripts/import_permitted_json.py --file export.json --source cppp
        </pre>
      </article>
    </>
  );
}
