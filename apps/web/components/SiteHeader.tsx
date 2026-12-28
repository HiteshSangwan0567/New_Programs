"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect } from "react";

const NAV_ITEMS = [
  { href: "/dashboard", label: "Dashboard" },
  { href: "/tenders", label: "Tenders" },
  { href: "/companies", label: "Company Profile" },
  { href: "/matches", label: "Matches" },
  { href: "/saved", label: "Bid Readiness" },
  { href: "/calendar", label: "Calendar" },
  { href: "/billing", label: "Pricing" },
  { href: "/data-sources", label: "Sources" },
];

export function SiteHeader() {
  const pathname = usePathname();

  useEffect(() => {
    if (typeof window !== "undefined" && !Object.hasOwn(HTMLElement.prototype, "popover")) {
      // Progressive enhancement fallback only when native Popover is absent.
      return;
    }
  }, []);

  return (
    <header className="site-header">
      <div className="container header-inner">
        <Link className="site-brand" href="/">
          <span className="brand-mark" aria-hidden="true">
            BS
          </span>
          <span>BidSutra</span>
        </Link>

        <nav className="site-nav" aria-label="Primary">
          <button
            className="menu-button"
            type="button"
            aria-controls="bidsutra-nav-menu"
            {...({ popoverTarget: "bidsutra-nav-menu", popoverTargetAction: "toggle" } as Record<
              string,
              string
            >)}
          >
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path
                d="M4 6h16M4 12h16M4 18h16"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
              />
            </svg>
            <span>Menu</span>
          </button>

          <ul
            id="bidsutra-nav-menu"
            className="site-menu"
            {...({ popover: "auto" } as Record<string, string>)}
          >
            {NAV_ITEMS.map((item) => {
              const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
              return (
                <li key={item.href}>
                  <Link href={item.href} aria-current={active ? "page" : undefined}>
                    {item.label}
                  </Link>
                </li>
              );
            })}
          </ul>
        </nav>
      </div>
    </header>
  );
}
