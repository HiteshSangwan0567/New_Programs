"use client";

import { FormEvent, useState } from "react";
import { API_BASE } from "@/lib/api";

export default function CompaniesPage() {
  const [token, setToken] = useState("");
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setStatusMessage(null);
    setErrorMessage(null);
    if (!token.trim()) {
      setErrorMessage(
        "Connect Supabase Auth or paste a local development Bearer JWT (from scripts/mint_dev_jwt.py) to persist your profile."
      );
      return;
    }
    const fd = new FormData(e.currentTarget);
    const payload = {
      legal_name: String(fd.get("legal_name") || ""),
      primary_sector: String(fd.get("primary_sector") || "it_software"),
      state_code: String(fd.get("state_code") || "IN-MH"),
      annual_turnover: fd.get("annual_turnover") ? Number(fd.get("annual_turnover")) : null,
      avg_turnover_3y: fd.get("avg_turnover_3y") ? Number(fd.get("avg_turnover_3y")) : null,
      consultancy_turnover: fd.get("consultancy_turnover")
        ? Number(fd.get("consultancy_turnover"))
        : null,
      years_experience: fd.get("years_experience") ? Number(fd.get("years_experience")) : null,
      employee_count: fd.get("employee_count") ? Number(fd.get("employee_count")) : null,
      has_gst: fd.get("has_gst") === "on",
      has_pan: fd.get("has_pan") === "on",
      is_incorporation_on_file: fd.get("is_incorporation_on_file") === "on",
    };

    setSubmitting(true);
    try {
      const res = await fetch(`${API_BASE}/companies`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token.trim()}`,
        },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (!res.ok) {
        setErrorMessage(data.detail || `Request failed (${res.status}).`);
      } else {
        setStatusMessage(`Saved company profile "${data.legal_name}" (id: ${data.id}).`);
      }
    } catch {
      setErrorMessage(`Could not reach FastAPI backend at ${API_BASE}.`);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <>
      <div className="page-header">
        <div>
          <h1>Company Intelligence Profile</h1>
          <p className="lead">
            Enter financial capacity, sector alignment, and statutory documents once so BidSutra can
            evaluate tender eligibility deterministically.
          </p>
        </div>
      </div>

      <div className="grid-2">
        <article className="card">
          <h2>Create Profile</h2>
          <form onSubmit={handleSubmit} style={{ display: "grid", gap: "1rem" }}>
            <div className="field">
              <label htmlFor="legal_name">Legal company name *</label>
              <input id="legal_name" name="legal_name" type="text" required placeholder="e.g. ABC Technology Solutions Pvt Ltd" />
            </div>

            <div className="field">
              <label htmlFor="primary_sector">Primary sector *</label>
              <select id="primary_sector" name="primary_sector" required defaultValue="it_software">
                <option value="it_software">IT &amp; Software</option>
                <option value="consultancy">Consultancy (PMU / PMC / DPR)</option>
              </select>
            </div>

            <div className="field">
              <label htmlFor="state_code">Registered state</label>
              <select id="state_code" name="state_code" defaultValue="IN-MH">
                <option value="IN-MH">Maharashtra (IN-MH)</option>
                <option value="IN-DL">Delhi (IN-DL)</option>
                <option value="IN-KA">Karnataka (IN-KA)</option>
                <option value="IN-GJ">Gujarat (IN-GJ)</option>
              </select>
            </div>

            <div className="grid-2" style={{ gap: "0.75rem" }}>
              <div className="field">
                <label htmlFor="annual_turnover">Annual turnover (INR)</label>
                <input id="annual_turnover" name="annual_turnover" type="number" min="0" inputMode="numeric" placeholder="80000000" />
              </div>
              <div className="field">
                <label htmlFor="avg_turnover_3y">3-FY avg turnover (INR)</label>
                <input id="avg_turnover_3y" name="avg_turnover_3y" type="number" min="0" inputMode="numeric" placeholder="75000000" />
              </div>
            </div>

            <div className="field">
              <label htmlFor="consultancy_turnover">Consultancy-only turnover (INR)</label>
              <input id="consultancy_turnover" name="consultancy_turnover" type="number" min="0" inputMode="numeric" aria-describedby="consult-help" />
              <span id="consult-help" className="hint">
                Required separately for PMU/PMC/DPR tenders — total turnover alone cannot auto-pass.
              </span>
            </div>

            <div className="grid-2" style={{ gap: "0.75rem" }}>
              <div className="field">
                <label htmlFor="years_experience">Years in operation</label>
                <input id="years_experience" name="years_experience" type="number" min="0" step="0.5" />
              </div>
              <div className="field">
                <label htmlFor="employee_count">Full-time employees</label>
                <input id="employee_count" name="employee_count" type="number" min="0" />
              </div>
            </div>

            <fieldset style={{ border: "1px solid var(--border-subtle)", borderRadius: "var(--radius-sm)", padding: "0.75rem 1rem" }}>
              <legend style={{ fontWeight: 600, fontSize: "0.875rem", paddingInline: "0.3rem" }}>
                Statutory registrations on file
              </legend>
              <div style={{ display: "flex", flexWrap: "wrap", gap: "1rem" }}>
                <label style={{ display: "inline-flex", alignItems: "center", gap: "0.4rem" }}>
                  <input type="checkbox" name="has_gst" /> GST registration
                </label>
                <label style={{ display: "inline-flex", alignItems: "center", gap: "0.4rem" }}>
                  <input type="checkbox" name="has_pan" /> PAN card
                </label>
                <label style={{ display: "inline-flex", alignItems: "center", gap: "0.4rem" }}>
                  <input type="checkbox" name="is_incorporation_on_file" /> Incorporation certificate
                </label>
              </div>
            </fieldset>

            <div className="field">
              <label htmlFor="dev_jwt">Session Bearer JWT (Supabase Auth pending)</label>
              <input
                id="dev_jwt"
                type="password"
                autoComplete="off"
                value={token}
                onChange={(e) => setToken(e.target.value)}
                aria-describedby="jwt-help"
              />
              <span id="jwt-help" className="hint">
                Never stored in localStorage. For local API testing, mint a token with{" "}
                <span className="mono">scripts/mint_dev_jwt.py</span> and call{" "}
                <span className="mono">POST /api/v1/auth/profile</span> first.
              </span>
            </div>

            {errorMessage ? (
              <div role="alert" className="badge badge-fail" style={{ borderRadius: "var(--radius-sm)", padding: "0.65rem 0.8rem", whiteSpace: "normal" }}>
                ✕ {errorMessage}
              </div>
            ) : null}
            {statusMessage ? (
              <div role="status" className="badge badge-pass" style={{ borderRadius: "var(--radius-sm)", padding: "0.65rem 0.8rem", whiteSpace: "normal" }}>
                ✓ {statusMessage}
              </div>
            ) : null}

            <button type="submit" className="btn btn-primary" disabled={submitting}>
              {submitting ? "Saving…" : "Save company profile"}
            </button>
          </form>
        </article>

        <article className="card">
          <h2>Private Document Vault Policy</h2>
          <p className="muted">
            Company documents (incorporation, GST, PAN, audited financials, work orders, completion
            certificates, ISO certificates) are stored in a <strong>private</strong> Supabase
            Storage bucket scoped strictly to{" "}
            <span className="mono">&#123;organisation_id&#125;/&#123;company_id&#125;/</span>.
          </p>
          <ul style={{ paddingInlineStart: "1.2rem", display: "grid", gap: "0.5rem" }}>
            <li>Never exposed via public URLs — short-lived signed URLs only (60–300s).</li>
            <li>Track certificate expiry dates to prevent disqualification near closing.</li>
            <li>Having a file on disk never auto-passes a requirement without evidence verification.</li>
          </ul>
          <p className="hint" style={{ marginBlockStart: "1rem" }}>
            Status: upload-url endpoint fails closed with <span className="mono">501</span> until{" "}
            <span className="mono">SUPABASE_URL</span> is provisioned.
          </p>
        </article>
      </div>
    </>
  );
}
