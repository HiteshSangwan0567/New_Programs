import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Deadline Calendar",
};

const DEMO_EVENTS = [
  { date: "01 Jan 2027", type: "Pre-Bid Meeting", title: "[DEMO] Cloud Security Audit & SOC Monitoring" },
  { date: "03 Jan 2027", type: "Pre-Bid Meeting", title: "[DEMO] IT System Development & AMC" },
  { date: "07 Jan 2027", type: "Submission Deadline", title: "[DEMO] Cloud Security Audit & SOC Monitoring" },
  { date: "11 Jan 2027", type: "Certificate Expiry", title: "ISO 27001 Certificate (DEMO ABC Tech)" },
  { date: "15 Jan 2027", type: "Submission Deadline", title: "[DEMO] IT System Development & AMC (extended)" },
];

export default function CalendarPage() {
  return (
    <>
      <div className="page-header">
        <div>
          <h1>Deadline &amp; Expiry Calendar</h1>
          <p className="lead">
            Central timeline of pre-bid meetings, submission deadlines, and company certificate
            expiries. Always recheck the official portal before submission.
          </p>
        </div>
      </div>

      <article className="card">
        <ul style={{ listStyle: "none", padding: 0, margin: 0, display: "grid", gap: "0.85rem" }}>
          {DEMO_EVENTS.map((ev) => (
            <li
              key={`${ev.date}-${ev.title}`}
              style={{
                display: "flex",
                flexWrap: "wrap",
                justifyContent: "space-between",
                gap: "0.5rem 1.5rem",
                borderBlockEnd: "1px solid var(--border-subtle)",
                paddingBlockEnd: "0.7rem",
              }}
            >
              <div>
                <strong>{ev.title}</strong>
                <div className="hint">{ev.type}</div>
              </div>
              <span className="mono" style={{ fontWeight: 600 }}>{ev.date}</span>
            </li>
          ))}
        </ul>
      </article>
    </>
  );
}
