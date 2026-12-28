import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Bid Readiness Workspace",
};

const DEMO_CHECKLIST = [
  { item: "Certificate of Incorporation", clause: "Annexure A (p.24)", status: "PASS", cls: "badge-pass" },
  { item: "Audited Financials (last 3 FY)", clause: "Form FIN-1 (p.25)", status: "REVIEW", cls: "badge-review" },
  { item: "3 Similar Govt Project Completion Certs", clause: "Clause 4.3 (p.21)", status: "UNKNOWN", cls: "badge-unknown" },
  { item: "Valid ISO 27001 Certificate (renew before bid)", clause: "Clause 4.5 (p.22)", status: "EXPIRING", cls: "badge-review" },
  { item: "Non-Blacklisting Affidavit", clause: "Statutory", status: "PENDING", cls: "badge-unknown" },
];

export default function SavedPage() {
  return (
    <>
      <div className="page-header">
        <div>
          <h1>Bid-Readiness Workspace</h1>
          <p className="lead">
            Saving a tender automatically generates a clause-linked compliance checklist. BidSutra
            does not submit bids on customers&apos; behalf.
          </p>
        </div>
      </div>

      <div tabIndex={0} role="region" aria-labelledby="checklist-caption" className="table-wrapper">
        <table className="data-table">
          <caption id="checklist-caption">
            Illustrative checklist — [DEMO] IT System Development and 24-Month Maintenance
          </caption>
          <thead>
            <tr>
              <th scope="col">Requirement / Document</th>
              <th scope="col">Clause &amp; Page</th>
              <th scope="col">Readiness Status</th>
            </tr>
          </thead>
          <tbody>
            {DEMO_CHECKLIST.map((row) => (
              <tr key={row.item}>
                <th scope="row">{row.item}</th>
                <td data-label="Clause & Page" className="mono">{row.clause}</td>
                <td data-label="Readiness Status">
                  <span className={`badge ${row.cls}`}>{row.status}</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
