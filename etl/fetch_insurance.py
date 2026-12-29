#!/usr/bin/env python3
from __future__ import annotations
"""
Deterministic ETL for Kartesyo /insurance/ vertical.
Sources (100% public-domain U.S. government open data):
  1. BLS Public API v2 — Motor Vehicle Insurance CPI (CUUR0000SETE, 10-year monthly series)
  2. Texas Dept. of Insurance (TDI) — Home & Auto Rate Filings (data.texas.gov Socrata API: iubg-btfs)
  3. OpenFEMA API v3 — NFIP Flood Insurance Claims summary by state/year (no API key required)
"""

import json
import os
import re
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")
os.makedirs(DATA_DIR, exist_ok=True)

HEADERS = {"User-Agent": "KartesyoPublicDataBot/1.0 (https://kartesyo.com/methodology/)"}


def fetch_json(url: str, body: dict | None = None, timeout: int = 25):
    data = None
    headers = dict(HEADERS)
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return s[:64] or "unknown"


def parse_pct(val) -> float | None:
    if val is None:
        return None
    s = str(val).replace("%", "").replace(",", "").strip()
    if not s:
        return None
    try:
        return round(float(s), 2)
    except ValueError:
        return None


def fetch_bls_auto_cpi():
    """Fetch 10 years of monthly U.S. Motor Vehicle Insurance CPI (CUUR0000SETE)."""
    end_year = datetime.now(timezone.utc).year
    start_year = end_year - 9  # BLS unauthenticated v2 allows up to 10-year spans
    payload = {
        "seriesid": ["CUUR0000SETE"],
        "startyear": str(start_year),
        "endyear": str(end_year),
    }
    res = fetch_json("https://api.bls.gov/publicAPI/v2/timeseries/data/", body=payload)
    series = res.get("Results", {}).get("series", [])
    points = []
    if series:
        for item in series[0].get("data", []):
            period = item.get("period", "")
            if not period.startswith("M") or period == "M13":
                continue
            month = period[1:]
            year = item.get("year")
            try:
                val = round(float(item.get("value")), 3)
            except (TypeError, ValueError):
                continue
            points.append({
                "date": f"{year}-{month}-01",
                "label": f"{item.get('periodName', month)} {year}",
                "value": val,
            })
    points.sort(key=lambda x: x["date"])
    return points


def fetch_texas_tdi_filings(limit: int = 2000):
    """Fetch recent Texas Dept. of Insurance Home & Auto rate filings via Socrata API."""
    params = urllib.parse.urlencode({
        "$order": "received_date DESC",
        "$limit": str(limit),
    })
    url = f"https://data.texas.gov/resource/iubg-btfs.json?{params}"
    rows = fetch_json(url, timeout=30)
    filings = []
    for r in rows:
        pct = parse_pct(r.get("percent_change"))
        company = (r.get("company_name") or "").strip()
        if not company:
            continue
        recv = (r.get("received_date") or "")[:10]
        eff = (r.get("effective_date_new_business") or "")[:10]
        line_raw = (r.get("state_type_of_insurance") or "").strip()
        subtype = (r.get("state_subtype_of_insurance") or "").strip()
        line = "Auto" if "auto" in line_raw.lower() or "auto" in subtype.lower() else (
            "Homeowners" if "home" in line_raw.lower() or "dwelling" in line_raw.lower() or "renter" in subtype.lower() else (line_raw or "Property")
        )
        filings.append({
            "serff_id": (r.get("serff_id") or "").strip(),
            "company": company,
            "company_slug": slugify(company),
            "line": line,
            "subtype": subtype or line_raw,
            "product": (r.get("product_name") or "").replace("\ufffd", "").strip(),
            "percent_change": pct,
            "received_date": recv,
            "effective_date": eff,
            "status": (r.get("status") or "").strip(),
        })
    return filings


def fetch_openfema_claims_by_state():
    """Fetch recent NFIP flood insurance claims from OpenFEMA v3 to summarize state trends."""
    # Pull recent 4,000 paid claims across 2022-2026 in fast pages (1000 per page)
    select_fields = "state,yearOfLoss,dateOfLoss,amountPaidOnBuildingClaim,amountPaidOnContentsClaim,reportedZipCode"
    all_rows = []
    for skip in (0, 1000, 2000, 3000):
        params = urllib.parse.urlencode({
            "$filter": "yearOfLoss ge 2022",
            "$select": select_fields,
            "$orderby": "dateOfLoss desc",
            "$top": "1000",
            "$skip": str(skip),
        })
        url = f"https://www.fema.gov/api/open/v3/NfipClaims?{params}"
        try:
            res = fetch_json(url, timeout=30)
            batch = res.get("NfipClaims", [])
            if not batch:
                break
            all_rows.extend(batch)
        except Exception as e:
            print(f"[warn] OpenFEMA batch skip={skip} failed: {e}")
            break

    state_agg = defaultdict(lambda: {"claims": 0, "total_paid": 0.0, "by_month": defaultdict(lambda: {"claims": 0, "paid": 0.0}), "zips": defaultdict(int)})
    monthly_national = defaultdict(lambda: {"claims": 0, "paid": 0.0})

    for row in all_rows:
        st = (row.get("state") or "").strip().upper()
        if len(st) != 2:
            continue
        bldg = float(row.get("amountPaidOnBuildingClaim") or 0)
        cont = float(row.get("amountPaidOnContentsClaim") or 0)
        paid = max(0.0, bldg + cont)
        dol = (row.get("dateOfLoss") or "")[:7]  # YYYY-MM
        z = str(row.get("reportedZipCode") or "").strip()[:5]

        entry = state_agg[st]
        entry["claims"] += 1
        entry["total_paid"] += paid
        if dol and len(dol) == 7:
            entry["by_month"][dol]["claims"] += 1
            entry["by_month"][dol]["paid"] += paid
            monthly_national[dol]["claims"] += 1
            monthly_national[dol]["paid"] += paid
        if z and z.isdigit() and len(z) == 5:
            entry["zips"][z] += 1

    states_out = []
    for st, info in sorted(state_agg.items(), key=lambda kv: kv[1]["total_paid"], reverse=True):
        avg_paid = round(info["total_paid"] / info["claims"], 2) if info["claims"] else 0.0
        top_zips = [
            {"zip": z, "claims": c}
            for z, c in sorted(info["zips"].items(), key=lambda kv: kv[1], reverse=True)[:10]
        ]
        series = [
            {"date": f"{m}-01", "label": m, "value": round(v["paid"], 2), "claims": v["claims"]}
            for m, v in sorted(info["by_month"].items())
        ]
        states_out.append({
            "state": st,
            "claims_sample": info["claims"],
            "total_paid_sample": round(info["total_paid"], 2),
            "avg_payout": avg_paid,
            "top_zips": top_zips,
            "monthly_series": series,
        })

    national_series = [
        {"date": f"{m}-01", "label": m, "value": round(v["paid"], 2), "claims": v["claims"]}
        for m, v in sorted(monthly_national.items())
    ]

    return {
        "sample_size": len(all_rows),
        "states": states_out,
        "national_monthly": national_series,
    }


def main():
    synced_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    print("[etl:insurance] Fetching BLS Motor Vehicle Insurance CPI...")
    bls_cpi = fetch_bls_auto_cpi()
    print(f"  -> {len(bls_cpi)} monthly CPI points")

    print("[etl:insurance] Fetching Texas TDI Home & Auto Rate Filings...")
    tx_filings = fetch_texas_tdi_filings(limit=2000)
    print(f"  -> {len(tx_filings)} Texas TDI filings")

    print("[etl:insurance] Fetching OpenFEMA v3 NFIP Flood Claims sample...")
    fema = fetch_openfema_claims_by_state()
    print(f"  -> {fema['sample_size']} FEMA claims across {len(fema['states'])} states")

    # Build monthly average Texas rate-change series (Home vs Auto)
    tx_monthly = defaultdict(lambda: {"all": [], "home": [], "auto": []})
    company_map = defaultdict(list)
    for f in tx_filings:
        company_map[f["company_slug"]].append(f)
        ym = f["received_date"][:7]
        if ym and len(ym) == 7 and f["percent_change"] is not None:
            tx_monthly[ym]["all"].append(f["percent_change"])
            if f["line"] == "Homeowners":
                tx_monthly[ym]["home"].append(f["percent_change"])
            elif f["line"] == "Auto":
                tx_monthly[ym]["auto"].append(f["percent_change"])

    tx_monthly_series = []
    for ym, buckets in sorted(tx_monthly.items()):
        if not buckets["all"]:
            continue
        tx_monthly_series.append({
            "date": f"{ym}-01",
            "label": ym,
            "value": round(sum(buckets["all"]) / len(buckets["all"]), 2),
            "home_avg": round(sum(buckets["home"]) / len(buckets["home"]), 2) if buckets["home"] else None,
            "auto_avg": round(sum(buckets["auto"]) / len(buckets["auto"]), 2) if buckets["auto"] else None,
            "count": len(buckets["all"]),
        })

    # Top companies for programmatic SEO pages
    companies = []
    for slug, items in company_map.items():
        items_sorted = sorted(items, key=lambda x: x["received_date"], reverse=True)
        numeric_changes = [x["percent_change"] for x in items_sorted if x["percent_change"] is not None]
        non_zero = [x for x in numeric_changes if x != 0]
        latest = items_sorted[0]
        # Build chronological series for Robinhood-style insurer chart
        series = [
            {
                "date": x["received_date"],
                "label": f"{x['received_date']} ({x['line']})",
                "value": x["percent_change"],
                "serff_id": x["serff_id"],
            }
            for x in reversed(items_sorted)
            if x["received_date"] and x["percent_change"] is not None
        ]
        companies.append({
            "slug": slug,
            "name": latest["company"],
            "filing_count": len(items_sorted),
            "latest_date": latest["received_date"],
            "latest_change": latest["percent_change"],
            "max_hike": max(numeric_changes) if numeric_changes else None,
            "avg_non_zero_change": round(sum(non_zero) / len(non_zero), 2) if non_zero else 0.0,
            "lines": sorted({x["line"] for x in items_sorted}),
            "series": series,
            "filings": items_sorted[:40],
        })

    # Keep top 80 most active insurers for clean Phase 1 static SEO pages
    companies.sort(key=lambda c: (c["filing_count"], c["max_hike"] or 0), reverse=True)
    top_companies = companies[:80]

    # Top hikes leaderboard (non-zero positive hikes in last 365 days)
    positive_hikes = [
        f for f in tx_filings
        if f["percent_change"] is not None and f["percent_change"] > 0
    ]
    biggest_hikes = sorted(positive_hikes, key=lambda x: x["percent_change"], reverse=True)[:50]
    rate_cuts = sorted(
        [f for f in tx_filings if f["percent_change"] is not None and f["percent_change"] < 0],
        key=lambda x: x["percent_change"],
    )[:30]

    latest_cpi = bls_cpi[-1] if bls_cpi else None
    yoy_cpi = None
    if len(bls_cpi) >= 13:
        prev = bls_cpi[-13]["value"]
        if prev:
            yoy_cpi = round(((bls_cpi[-1]["value"] - prev) / prev) * 100, 2)

    summary = {
        "synced_at": synced_at,
        "sources": [
            {"name": "U.S. Bureau of Labor Statistics (CPI Series CUUR0000SETE)", "url": "https://www.bls.gov/cpi/"},
            {"name": "Texas Department of Insurance (data.texas.gov iubg-btfs)", "url": "https://data.texas.gov/dataset/Home-and-auto-rate-filings/iubg-btfs"},
            {"name": "OpenFEMA API v3 (NFIP Claims)", "url": "https://www.fema.gov/about/openfema/data-sets"},
        ],
        "bls_auto_cpi": {
            "latest": latest_cpi,
            "yoy_pct": yoy_cpi,
            "series": bls_cpi,
        },
        "texas_overview": {
            "total_filings_tracked": len(tx_filings),
            "positive_hikes_count": len(positive_hikes),
            "rate_cuts_count": len(rate_cuts),
            "avg_positive_hike": round(sum(f["percent_change"] for f in positive_hikes) / len(positive_hikes), 2) if positive_hikes else 0.0,
            "monthly_series": tx_monthly_series,
            "biggest_hikes": biggest_hikes[:25],
            "recent_filings": tx_filings[:120],
            "rate_cuts": rate_cuts[:15],
        },
        "fema_overview": {
            "sample_size": fema["sample_size"],
            "states_count": len(fema["states"]),
            "national_monthly": fema["national_monthly"],
            "top_states": [
                {k: v for k, v in st.items() if k != "monthly_series"}
                for st in fema["states"][:20]
            ],
        },
    }

    with open(os.path.join(DATA_DIR, "insurance_summary.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)
    with open(os.path.join(DATA_DIR, "insurance_companies.json"), "w", encoding="utf-8") as fh:
        json.dump({"synced_at": synced_at, "companies": top_companies}, fh, indent=2)
    with open(os.path.join(DATA_DIR, "insurance_states_fema.json"), "w", encoding="utf-8") as fh:
        json.dump({"synced_at": synced_at, "states": fema["states"]}, fh, indent=2)

    print("[etl:insurance] Done! Wrote data/insurance_*.json")


if __name__ == "__main__":
    main()
