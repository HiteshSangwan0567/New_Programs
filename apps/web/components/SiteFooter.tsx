import Link from "next/link";

export function SiteFooter() {
  return (
    <footer className="site-footer">
      <div className="container footer-grid">
        <div style={{ maxWidth: "62ch" }}>
          <strong>BidSutra</strong> — Every opportunity. Understood. Before the deadline.
          <p className="muted" style={{ marginBlock: "0.4rem 0" }}>
            Disclaimer: BidSutra is an independent private information service and is not a
            government portal. Official tender documents prevail over extracted summaries.
            Eligibility assessments are indicative only; businesses must independently verify
            eligibility before bidding. BidSutra does not guarantee awards or submit bids.
          </p>
        </div>
        <div className="footer-links">
          <Link href="/data-sources">Data Sources</Link>
          <Link href="/security">Security</Link>
          <Link href="/privacy">Privacy</Link>
          <Link href="/terms">Terms</Link>
          <Link href="/help">Help</Link>
          <Link href="/about">About</Link>
          <Link href="/billing">Pricing</Link>
          <Link href="/admin">Admin</Link>
        </div>
      </div>
    </footer>
  );
}
