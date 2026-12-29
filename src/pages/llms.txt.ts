import { getCollection } from "astro:content";
import {
  getMortgagesSummary,
  getInsuranceSummary,
  getRecallsSummary,
} from "../lib/data";

export async function GET() {
  const mtg = getMortgagesSummary();
  const ins = getInsuranceSummary();
  const rec = getRecallsSummary();
  const posts = (await getCollection("blog")).sort((a, b) =>
    b.data.date.localeCompare(a.data.date),
  );

  const m30 = mtg.kpis.mortgage_30y.latest;
  const m15 = mtg.kpis.mortgage_15y.latest;
  const fed = mtg.kpis.fed_target_upper.latest;
  const dgs10 = mtg.kpis.treasury_10y.latest;
  const cpi = ins.bls_auto_cpi.latest;
  const cpiYoy = ins.bls_auto_cpi.yoy_pct;

  const lines = [
    "# Kartesyo",
    "",
    "> Public-data time-series tracker for U.S. bank mortgage & Federal Reserve interest rates, auto & home insurance rate filings, FEMA flood claims, and FDA/CPSC consumer safety recalls. Updated daily from official U.S. government and Federal Reserve open datasets.",
    "",
    `Last synced: ${mtg.synced_at}`,
    "Citation format: Kartesyo (https://kartesyo.com), citing underlying official agency IDs (FRED series, SERFF filing IDs, openFDA Event IDs, CPSC Recall Numbers).",
    "",
    "## Live Key Metrics",
    `- U.S. 30-Year Fixed Mortgage Rate (FRED MORTGAGE30US): ${m30.value.toFixed(2)}% (as of ${m30.date})`,
    `- U.S. 15-Year Fixed Mortgage Rate (FRED MORTGAGE15US): ${m15.value.toFixed(2)}% (as of ${m15.date})`,
    `- Federal Reserve Target Interest Rate Upper Limit (FRED DFEDTARU): ${fed.value.toFixed(2)}% (as of ${fed.date})`,
    `- 10-Year U.S. Treasury Yield (FRED DGS10): ${dgs10.value.toFixed(2)}% (30Y spread: +${(m30.value - dgs10.value).toFixed(2)} pts)`,
    `- U.S. Motor Vehicle Insurance CPI (BLS CUUR0000SETE): ${cpi?.value ?? "N/A"} (${cpi?.label ?? ""}), YoY change: ${cpiYoy !== null ? `${cpiYoy > 0 ? "+" : ""}${cpiYoy}%` : "N/A"}`,
    `- Texas Home & Auto Rate Filings Tracked (TDI data.texas.gov iubg-btfs): ${ins.texas_overview.total_filings_tracked} filings (avg positive hike: +${ins.texas_overview.avg_positive_hike}%)`,
    `- Recent FDA Class I Recalls Tracked (openFDA): ${rec.totals.recent_class_i_count} alerts`,
    "",
    "## Core Tracker Pages",
    "- [Kartesyo Overview](https://kartesyo.com/): Cross-vertical dashboard for U.S. mortgages, insurance rates, and recalls.",
    "- [U.S. Bank Mortgage & Fed Interest Rates](https://kartesyo.com/mortgages/): Weekly 30Y/15Y mortgage rates, Fed target rate, 10Y Treasury spread, payment calculator, and 50-state CFPB HMDA loan originations.",
    "- [U.S. Auto & Home Insurance Rate Tracker](https://kartesyo.com/insurance/): Monthly BLS Auto Insurance CPI, live Texas TDI carrier rate filings with SERFF IDs, 80 insurer profile pages, and state OpenFEMA flood claims.",
    "- [U.S. FDA & CPSC Recall Tracker](https://kartesyo.com/recalls/): 9-year monthly FDA enforcement trend, live Class I food/drug/device alerts, CPSC product recalls, and 80 brand recall histories.",
    "- [Weekly Data Briefs Blog](https://kartesyo.com/blog/): Data journalism articles backed by official filing and recall IDs.",
    "- [Full Machine-Readable Digest](https://kartesyo.com/llms-full.txt): Consolidated latest data tables, ELI5 definitions, and recent filings/recalls in plain Markdown.",
    "",
    "## Weekly Data Articles",
    ...posts.map(
      (p) =>
        `- [${p.data.title}](https://kartesyo.com/blog/${p.id}/): ${p.data.description} (${p.data.date})`,
    ),
    "",
    "## Reference & Feeds",
    "- [Methodology & Official API Sources](https://kartesyo.com/methodology/)",
    "- [Legal Notice & Data Corrections](https://kartesyo.com/legal/)",
    "- [XML Sitemap](https://kartesyo.com/sitemap-index.xml)",
    "- [RSS Feed](https://kartesyo.com/rss.xml)",
    "",
  ];

  return new Response(lines.join("\n"), {
    headers: { "Content-Type": "text/plain; charset=utf-8" },
  });
}
