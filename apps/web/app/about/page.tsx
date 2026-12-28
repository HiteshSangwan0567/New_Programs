import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "About BidSutra",
};

export default function AboutPage() {
  return (
    <article className="card">
      <h1>About BidSutra</h1>
      <p className="lead">
        BidSutra is an independent Indian SaaS building the intelligence and bid-readiness layer
        for public procurement — starting with IT &amp; Software and PMU/PMC/DPR consultancies in
        Maharashtra and Central Government (CPPP).
      </p>
      <p className="muted">
        Tagline: <strong>Every opportunity. Understood. Before the deadline.</strong>
      </p>
      <p className="muted" style={{ marginBlockEnd: 0 }}>
        BidSutra is not a government portal, does not submit bids, and does not guarantee awards.
        Every requirement and deadline links back to its original official source.
      </p>
    </article>
  );
}
