import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Data Sources & Coverage",
};

const SOURCES = [
  {
    name: "Central Public Procurement Portal (CPPP / eProcure)",
    url: "https://eprocure.gov.in",
    release: "v1 (MVP)",
    access: "Pending legal/terms review",
    redistribution: "Unknown",
    status: "DISABLED",
  },
  {
    name: "Maharashtra eTendering Portal",
    url: "https://mahatenders.gov.in",
    release: "v1 (MVP)",
    access: "Pending legal/terms review",
    redistribution: "Unknown",
    status: "DISABLED",
  },
  {
    name: "Government e-Marketplace (GeM)",
    url: "https://gem.gov.in",
    release: "Phase 2",
    access: "Authorised/partnered access only",
    redistribution: "Unknown",
    status: "PLANNED",
  },
  {
    name: "World Bank Procurement / ADB / UNGM",
    url: "https://projects.worldbank.org/en/projects-operations/procurement",
    release: "Phase 3",
    access: "Official API / open-data terms check",
    redistribution: "Review required",
    status: "PLANNED",
  },
];

export default function DataSourcesPage() {
  return (
    <>
      <div className="page-header">
        <div>
          <h1>Data Sources &amp; Coverage Register</h1>
          <p className="lead">
            BidSutra never claims nationwide coverage before portals are legally reviewed and
            verified. No CAPTCHA bypass, login circumvention, or uncontrolled crawling is used.
          </p>
        </div>
      </div>

      <div
        tabIndex={0}
        role="region"
        aria-labelledby="sources-caption"
        className="table-wrapper"
      >
        <table className="data-table">
          <caption id="sources-caption">
            Live source access posture (synced with docs/04_DATA_SOURCE_REGISTER.md)
          </caption>
          <thead>
            <tr>
              <th scope="col">Portal</th>
              <th scope="col">Target Release</th>
              <th scope="col">Access Method</th>
              <th scope="col">Redistribution</th>
              <th scope="col">Connector Status</th>
            </tr>
          </thead>
          <tbody>
            {SOURCES.map((src) => (
              <tr key={src.name}>
                <th scope="row">
                  <a href={src.url} target="_blank" rel="noopener noreferrer">
                    {src.name} ↗
                  </a>
                </th>
                <td data-label="Target Release">{src.release}</td>
                <td data-label="Access Method">{src.access}</td>
                <td data-label="Redistribution">{src.redistribution}</td>
                <td data-label="Connector Status">
                  <span className={src.status === "DISABLED" ? "badge badge-review" : "badge badge-unknown"}>
                    {src.status}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
