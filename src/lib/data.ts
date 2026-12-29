import fs from "node:fs";
import path from "node:path";

const DATA_DIR = path.resolve(process.cwd(), "data");

function readJson<T>(fileName: string): T {
  const fullPath = path.join(DATA_DIR, fileName);
  const raw = fs.readFileSync(fullPath, "utf-8");
  return JSON.parse(raw) as T;
}

export interface TimePoint {
  date: string;
  label: string;
  value: number;
  [key: string]: unknown;
}

export interface TxFiling {
  serff_id: string;
  company: string;
  company_slug: string;
  line: string;
  subtype: string;
  product: string;
  percent_change: number | null;
  received_date: string;
  effective_date: string;
  status: string;
}

export interface InsuranceSummary {
  synced_at: string;
  sources: { name: string; url: string }[];
  bls_auto_cpi: {
    latest: TimePoint | null;
    yoy_pct: number | null;
    series: TimePoint[];
  };
  texas_overview: {
    total_filings_tracked: number;
    positive_hikes_count: number;
    rate_cuts_count: number;
    avg_positive_hike: number;
    monthly_series: (TimePoint & { home_avg?: number | null; auto_avg?: number | null; count?: number })[];
    biggest_hikes: TxFiling[];
    recent_filings: TxFiling[];
    rate_cuts: TxFiling[];
  };
  fema_overview: {
    sample_size: number;
    states_count: number;
    national_monthly: (TimePoint & { claims?: number })[];
    top_states: {
      state: string;
      claims_sample: number;
      total_paid_sample: number;
      avg_payout: number;
      top_zips: { zip: string; claims: number }[];
    }[];
  };
}

export interface InsuranceCompany {
  slug: string;
  name: string;
  filing_count: number;
  latest_date: string;
  latest_change: number | null;
  max_hike: number | null;
  avg_non_zero_change: number;
  lines: string[];
  series: (TimePoint & { serff_id?: string })[];
  filings: TxFiling[];
}

export interface StateFemaRecord {
  state: string;
  claims_sample: number;
  total_paid_sample: number;
  avg_payout: number;
  top_zips: { zip: string; claims: number }[];
  monthly_series: (TimePoint & { claims?: number })[];
}

export interface RecallRecord {
  source: string;
  category: string;
  record_id: string;
  recall_number: string;
  firm: string;
  firm_slug: string;
  classification: string;
  status: string;
  date: string;
  state: string;
  reason: string;
  product: string;
  distribution: string;
  url: string;
}

export interface RecallsSummary {
  synced_at: string;
  sources: { name: string; url: string }[];
  totals: {
    fda_food_archive: number;
    fda_drug_archive: number;
    fda_device_archive: number;
    cpsc_since_2024: number;
    recent_class_i_count: number;
  };
  monthly_series: (TimePoint & { food?: number; drug?: number; device?: number; cpsc?: number })[];
  class_i_alerts: RecallRecord[];
  recent_recalls: RecallRecord[];
}

export interface RecallBrand {
  slug: string;
  name: string;
  recall_count: number;
  class_i_count: number;
  latest_date: string;
  categories: string[];
  sources: string[];
  series: TimePoint[];
  recalls: RecallRecord[];
}

export interface HmdaStateRecord {
  state: string;
  year: number;
  originations: number;
  total_volume: number;
  avg_loan_amount: number;
}

export interface MortgagesSummary {
  synced_at: string;
  sources: { name: string; url: string }[];
  kpis: {
    mortgage_30y: { latest: TimePoint; yoy_pts: number | null; sample_monthly_400k: number };
    mortgage_15y: { latest: TimePoint; yoy_pts: number | null; sample_monthly_400k: number };
    fed_target_upper: { latest: TimePoint; yoy_pts: number | null };
    treasury_10y: { latest: TimePoint; yoy_pts: number | null };
    mortgage_spread: { latest: TimePoint | null; yoy_pts: number | null };
    median_home_price: { latest: TimePoint | null };
  };
  series: {
    mortgage_30y: TimePoint[];
    mortgage_15y: TimePoint[];
    fed_target_upper: TimePoint[];
    fed_funds_monthly: TimePoint[];
    treasury_10y: TimePoint[];
    mortgage_spread: TimePoint[];
    median_home_price: TimePoint[];
  };
  hmda_states: HmdaStateRecord[];
}

export function getMortgagesSummary(): MortgagesSummary {
  return readJson<MortgagesSummary>("mortgages_summary.json");
}

export function getInsuranceSummary(): InsuranceSummary {
  return readJson<InsuranceSummary>("insurance_summary.json");
}

export function getInsuranceCompanies(): { synced_at: string; companies: InsuranceCompany[] } {
  return readJson<{ synced_at: string; companies: InsuranceCompany[] }>("insurance_companies.json");
}

export function getInsuranceStatesFema(): { synced_at: string; states: StateFemaRecord[] } {
  return readJson<{ synced_at: string; states: StateFemaRecord[] }>("insurance_states_fema.json");
}

export function getRecallsSummary(): RecallsSummary {
  return readJson<RecallsSummary>("recalls_summary.json");
}

export function getRecallBrands(): { synced_at: string; brands: RecallBrand[] } {
  return readJson<{ synced_at: string; brands: RecallBrand[] }>("recalls_brands.json");
}

export const US_STATE_NAMES: Record<string, string> = {
  AL: "Alabama", AK: "Alaska", AZ: "Arizona", AR: "Arkansas", CA: "California",
  CO: "Colorado", CT: "Connecticut", DE: "Delaware", DC: "District of Columbia",
  FL: "Florida", GA: "Georgia", HI: "Hawaii", ID: "Idaho", IL: "Illinois",
  IN: "Indiana", IA: "Iowa", KS: "Kansas", KY: "Kentucky", LA: "Louisiana",
  ME: "Maine", MD: "Maryland", MA: "Massachusetts", MI: "Michigan", MN: "Minnesota",
  MS: "Mississippi", MO: "Missouri", MT: "Montana", NE: "Nebraska", NV: "Nevada",
  NH: "New Hampshire", NJ: "New Jersey", NM: "New Mexico", NY: "New York",
  NC: "North Carolina", ND: "North Dakota", OH: "Ohio", OK: "Oklahoma", OR: "Oregon",
  PA: "Pennsylvania", PR: "Puerto Rico", RI: "Rhode Island", SC: "South Carolina",
  SD: "South Dakota", TN: "Tennessee", TX: "Texas", UT: "Utah", VT: "Vermont",
  VA: "Virginia", VI: "U.S. Virgin Islands", WA: "Washington", WV: "West Virginia",
  WI: "Wisconsin", WY: "Wyoming",
};

export function fmtPct(val: number | null | undefined, signed = true): string {
  if (val === null || val === undefined || Number.isNaN(val)) return "—";
  const sign = signed && val > 0 ? "+" : "";
  return `${sign}${val.toFixed(1)}%`;
}

export function fmtCurrency(val: number | null | undefined): string {
  if (val === null || val === undefined || Number.isNaN(val)) return "—";
  if (Math.abs(val) >= 1_000_000) return `$${(val / 1_000_000).toFixed(2)}M`;
  if (Math.abs(val) >= 1_000) return `$${Math.round(val).toLocaleString("en-US")}`;
  return `$${val.toFixed(0)}`;
}

export function fmtNum(val: number | null | undefined): string {
  if (val === null || val === undefined || Number.isNaN(val)) return "—";
  return Math.round(val).toLocaleString("en-US");
}

export function fmtShortDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  const parts = iso.slice(0, 10).split("-").map(Number);
  if (parts.length !== 3 || parts.some(Number.isNaN)) return iso;
  const d = new Date(Date.UTC(parts[0], parts[1] - 1, parts[2]));
  return d.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric", timeZone: "UTC" });
}
