import {
  getMortgagesSummary,
  getInsuranceSummary,
  getRecallsSummary,
  US_STATE_NAMES,
} from "../lib/data";

export async function GET() {
  const mtg = getMortgagesSummary();
  const ins = getInsuranceSummary();
  const rec = getRecallsSummary();

  const m30 = mtg.kpis.mortgage_30y.latest;
  const m15 = mtg.kpis.mortgage_15y.latest;
  const fed = mtg.kpis.fed_target_upper.latest;
  const dgs10 = mtg.kpis.treasury_10y.latest;

  const lines = [
    "# Kartesyo — Full Live Public-Data Digest (llms-full.txt)",
    "",
    `Canonical URL: https://kartesyo.com/`,
    `Last synced: ${mtg.synced_at}`,
    "",
    "## 1. U.S. Bank Mortgage & Federal Reserve Rates (https://kartesyo.com/mortgages/)",
    `- 30-Year Fixed Mortgage Rate (FRED MORTGAGE30US): ${m30.value.toFixed(2)}% as of ${m30.date} (est. $${Math.round(mtg.kpis.mortgage_30y.sample_monthly_400k)}/mo P&I on a $400,000 loan).`,
    `- 15-Year Fixed Mortgage Rate (FRED MORTGAGE15US): ${m15.value.toFixed(2)}% as of ${m15.date}.`,
    `- Federal Reserve Target Rate Upper Limit (FRED DFEDTARU): ${fed.value.toFixed(2)}% as of ${fed.date}.`,
    `- 10-Year Treasury Yield (FRED DGS10): ${dgs10.value.toFixed(2)}% as of ${dgs10.date}.`,
    `- 30Y Mortgage minus 10Y Treasury Spread: +${(m30.value - dgs10.value).toFixed(2)} percentage points.`,
    "",
    "### Plain-English Guide (ELI5)",
    "- **30-Year Fixed Mortgage**: Average yearly interest rate U.S. banks charge for a 30-year home loan. Rising rates increase monthly payments (~$250/mo per +1% on a $400k loan); falling rates lower payments and reopen refinancing.",
    "- **Federal Reserve Target Rate**: Overnight interbank policy rate set by the FOMC. Higher Fed rates raise credit card, HELOC, and savings yields; 30-year mortgages track the 10-Year Treasury yield more closely.",
    "",
    "### Top 15 States by Originated Mortgage Volume (CFPB HMDA)",
    ...mtg.hmda_states.slice(0, 15).map(
      (s) =>
        `- ${US_STATE_NAMES[s.state] || s.state} (${s.state}): ${s.originations.toLocaleString("en-US")} originated loans, avg loan $${s.avg_loan_amount.toLocaleString("en-US")}`,
    ),
    "",
    "## 2. U.S. Auto & Home Insurance Rates (https://kartesyo.com/insurance/)",
    `- BLS Motor Vehicle Insurance CPI (CUUR0000SETE): ${ins.bls_auto_cpi.latest?.value ?? "N/A"} (${ins.bls_auto_cpi.latest?.label ?? ""}), YoY change: ${ins.bls_auto_cpi.yoy_pct ?? "N/A"}%.`,
    `- Texas TDI Filings Tracked (data.texas.gov iubg-btfs): ${ins.texas_overview.total_filings_tracked} filings, avg positive hike +${ins.texas_overview.avg_positive_hike}%.`,
    "",
    "### Largest Recent Texas Home & Auto Filed Rate Increases",
    ...ins.texas_overview.biggest_hikes.slice(0, 15).map(
      (f) =>
        `- ${f.company} (${f.line}): +${f.percent_change}% | Received ${f.received_date} | Status: ${f.status} | SERFF #${f.serff_id} | https://kartesyo.com/insurance/company/${f.company_slug}/`,
    ),
    "",
    "## 3. U.S. FDA & CPSC Consumer Recalls (https://kartesyo.com/recalls/)",
    `- FDA Enforcement Archive Totals: Food=${rec.totals.fda_food_archive}, Drug=${rec.totals.fda_drug_archive}, Device=${rec.totals.fda_device_archive}.`,
    `- CPSC Consumer Product Recalls (since 2024): ${rec.totals.cpsc_since_2024}.`,
    "",
    "### Recent High-Severity FDA Class I Recalls",
    ...rec.class_i_alerts.slice(0, 15).map(
      (r) =>
        `- ${r.firm} (${r.category}, ${r.date}, ${r.record_id}): ${r.reason} | https://kartesyo.com/recalls/brand/${r.firm_slug}/`,
    ),
    "",
  ];

  return new Response(lines.join("\n"), {
    headers: { "Content-Type": "text/plain; charset=utf-8" },
  });
}
