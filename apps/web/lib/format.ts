export function formatINR(value: number | null | undefined, currency = "INR"): string {
  if (value === null || value === undefined) {
    return "Unverified / Not published";
  }
  if (currency === "INR") {
    if (value >= 10_000_000) {
      return `₹${(value / 10_000_000).toFixed(2)} Cr`;
    }
    if (value >= 100_000) {
      return `₹${(value / 100_000).toFixed(2)} L`;
    }
    return `₹${value.toLocaleString("en-IN")}`;
  }
  return `${currency} ${value.toLocaleString("en-US")}`;
}

export function formatDate(iso: string | null | undefined): string {
  if (!iso) return "Unverified";
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return iso;
  return parsed.toLocaleDateString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}

export function sectorLabel(code: string): string {
  const map: Record<string, string> = {
    it_software: "IT & Software",
    consultancy: "Consultancy / PMU / DPR",
    civil_infra: "Civil & Infrastructure",
    electrical: "Electrical",
  };
  return map[code] ?? code;
}

export function regionLabel(code: string): string {
  const map: Record<string, string> = {
    "IN-MH": "Maharashtra",
    "IN-CENTRAL": "Central Govt (CPPP)",
    "IN-DL": "Delhi",
  };
  return map[code] ?? code;
}
