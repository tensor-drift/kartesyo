#!/usr/bin/env python3
"""
Deterministic Weekly Blog Brief Generator for Kartesyo.
Reads freshly fetched data/insurance_summary.json and data/recalls_summary.json
and emits a factual, citation-backed Markdown brief ready for human editing or
optional enrichment by a local/cheap LLM (set OLLAMA_MODEL or LLM_API_URL).
"""

import json
import os
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")


def load_json(name: str):
    path = os.path.join(DATA_DIR, name)
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def main():
    mtg = load_json("mortgages_summary.json")
    ins = load_json("insurance_summary.json")
    rec = load_json("recalls_summary.json")
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    mk = mtg.get("kpis") or {}
    m30 = (mk.get("mortgage_30y") or {}).get("latest") or {}
    m15 = (mk.get("mortgage_15y") or {}).get("latest") or {}
    fed = (mk.get("fed_target_upper") or {}).get("latest") or {}
    d10 = (mk.get("treasury_10y") or {}).get("latest") or {}

    latest_cpi = (ins.get("bls_auto_cpi") or {}).get("latest") or {}
    yoy = (ins.get("bls_auto_cpi") or {}).get("yoy_pct")
    top_hikes = (ins.get("texas_overview") or {}).get("biggest_hikes", [])[:5]
    class_i = (rec.get("class_i_alerts") or [])[:5]

    lines = [
        f"# Kartesyo Weekly Public-Data Brief ({today})",
        "",
        "## Mortgages & Federal Reserve Highlights (FRED)",
        f"- **30-Year Fixed Mortgage (`MORTGAGE30US`)**: {m30.get('value', 'N/A')}% ({m30.get('date', '')})",
        f"- **15-Year Fixed Mortgage (`MORTGAGE15US`)**: {m15.get('value', 'N/A')}% ({m15.get('date', '')})",
        f"- **Federal Reserve Target Rate (`DFEDTARU`)**: {fed.get('value', 'N/A')}% ({fed.get('date', '')})",
        f"- **10-Year Treasury Yield (`DGS10`)**: {d10.get('value', 'N/A')}% ({d10.get('date', '')})",
        "",
        "## Insurance Highlights (Public-Domain Filings & BLS CPI)",
        f"- **U.S. Auto Insurance CPI (`CUUR0000SETE`)**: {latest_cpi.get('value', 'N/A')} ({latest_cpi.get('label', 'Latest')}), YoY change: {yoy}%.",
        "- **Largest Recent Texas Home/Auto Rate Filings (TDI `data.texas.gov`):**",
    ]
    for h in top_hikes:
        lines.append(
            f"  - **{h['company']}** ({h['line']}): **+{h['percent_change']}%** — Status: {h['status']}, Received: {h['received_date']}, Official Filing `{h['serff_id']}`"
        )

    lines += [
        "",
        "## Safety & Recall Highlights (openFDA & CPSC)",
        "- **Recent FDA Class I Recalls:**",
    ]
    for r in class_i:
        lines.append(
            f"  - **{r['firm']}** ({r['category']}): {r['reason'][:140]}... — Date: {r['date']}, Official ID `{r['record_id']}`"
        )

    out_path = os.path.join(DATA_DIR, "weekly_brief.md")
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print(f"[etl:brief] Wrote {out_path}")


if __name__ == "__main__":
    main()
