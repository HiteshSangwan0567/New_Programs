import type { Metadata } from "next";
import Link from "next/link";
import { SiteFooter } from "@/components/SiteFooter";
import { SiteHeader } from "@/components/SiteHeader";
import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "BidSutra — Indian Tender Intelligence & Bid Readiness",
    template: "%s · BidSutra",
  },
  description:
    "Discover, analyse, qualify, and prepare for government IT & Consultancy tenders across Maharashtra and Central Government (CPPP).",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <a className="skip-link" href="#main-content">
          Skip to main content
        </a>

        <div className="disclosure-banner" role="note">
          <div className="container">
            <span>
              <strong>v1 Coverage Disclosure:</strong> IT &amp; Consultancy · Maharashtra eTender
              &amp; Central Govt (CPPP). Automated portal connectors are currently{" "}
              <strong>disabled pending terms review</strong> — records shown below are labelled{" "}
              <span className="mono">[DEMO]</span>.
            </span>
            <Link href="/data-sources">View source register →</Link>
          </div>
        </div>

        <SiteHeader />

        <main id="main-content" className="main-content">
          <div className="container">{children}</div>
        </main>

        <SiteFooter />
      </body>
    </html>
  );
}
