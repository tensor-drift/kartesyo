#!/usr/bin/env python3
from __future__ import annotations
"""
Deterministic ETL for Kartesyo /mortgages/ vertical.
Sources (100% public-domain U.S. government & Federal Reserve open data):
  1. FRED (Federal Reserve Bank of St. Louis) public CSV series (no API key):
     - MORTGAGE30US: Freddie Mac 30-Year Fixed Rate Mortgage Average (weekly)
     - MORTGAGE15US: Freddie Mac 15-Year Fixed Rate Mortgage Average (weekly)
     - FEDFUNDS: Effective Federal Funds Rate (monthly)
     - DFEDTARU: Federal Funds Target Range - Upper Limit (daily)
     - DGS10: 10-Year Treasury Constant Maturity Yield (daily)
     - MSPUS: Median Sales Price of Houses Sold in the U.S. (quarterly, Census/HUD)
  2. CFPB HMDA Public Data Browser API:
     - Originated mortgage volume & average loan size by U.S. state (actions_taken=1)
"""

import json
import os
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")
os.makedirs(DATA_DIR, exist_ok=True)

HEADERS = {"User-Agent": "KartesyoPublicDataBot/1.0 (https://kartesyo.com/methodology/)"}

US_STATES = [
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "DC", "FL",
    "GA", "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME",
    "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH",
    "NJ", "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI",
    "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY",
]


def fetch_fred_csv(series_id: str, min_date: str = "2010-01-01", downsample: str = "none"):
    """Fetch public FRED CSV series. downsample: 'none' | 'weekly' | 'monthly'."""
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=20) as resp:
        lines = resp.read().decode("utf-8", errors="replace").strip().splitlines()

    raw_points = []
    for line in lines[1:]:
        parts = line.split(",")
        if len(parts) < 2:
            continue
        dt, val_s = parts[0].strip(), parts[1].strip()
        if not dt or dt < min_date or val_s in ("", "."):
            continue
        try:
            val = round(float(val_s), 3)
        except ValueError:
            continue
        raw_points.append({"date": dt, "label": dt, "value": val})

    if downsample == "monthly":
        by_month = {}
        for p in raw_points:
            by_month[p["date"][:7]] = p  # keep latest observation in each month
        return [by_month[k] for k in sorted(by_month.keys())]
    if downsample == "weekly":
        by_week = {}
        for p in raw_points:
            # ISO week bucket
            d = datetime.strptime(p["date"], "%Y-%m-%d")
            wk = f"{d.isocalendar()[0]}-W{d.isocalendar()[1]:02d}"
            by_week[wk] = p
        return [by_week[k] for k in sorted(by_week.keys())]
    return raw_points


def fetch_hmda_state(state: str, year: int = 2024):
    """Fetch originated mortgage count and total volume for a state from CFPB HMDA API."""
    url = (
        f"https://ffiec.cfpb.gov/v2/data-browser-api/view/aggregations"
        f"?states={state}&years={year}&actions_taken=1"
    )
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        aggs = data.get("aggregations") or []
        if not aggs:
            return None
        row = aggs[0]
        count = int(row.get("count") or 0)
        total_amt = float(row.get("sum") or 0.0)
        avg_loan = round(total_amt / count) if count else 0
        return {
            "state": state,
            "year": year,
            "originations": count,
            "total_volume": round(total_amt),
            "avg_loan_amount": avg_loan,
        }
    except Exception as e:
        print(f"[warn] HMDA {state} failed: {e}")
        return None


def calc_monthly_payment(principal: float, annual_rate_pct: float, years: int = 30) -> float:
    r = (annual_rate_pct / 100.0) / 12.0
    n = years * 12
    if r <= 0:
        return round(principal / n, 2)
    pmt = principal * (r * (1 + r) ** n) / ((1 + r) ** n - 1)
    return round(pmt, 2)


def main():
    synced_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    print("[etl:mortgages] Fetching FRED mortgage & Federal Reserve series...")

    m30 = fetch_fred_csv("MORTGAGE30US", min_date="2015-01-01")
    m15 = fetch_fred_csv("MORTGAGE15US", min_date="2015-01-01")
    fed_monthly = fetch_fred_csv("FEDFUNDS", min_date="2010-01-01")
    fed_target = fetch_fred_csv("DFEDTARU", min_date="2015-01-01", downsample="weekly")
    dgs10 = fetch_fred_csv("DGS10", min_date="2015-01-01", downsample="weekly")
    median_home = fetch_fred_csv("MSPUS", min_date="2010-01-01")

    print(
        f"  -> 30Y={len(m30)} pts ({m30[-1]['value']}%), "
        f"15Y={len(m15)} pts ({m15[-1]['value']}%), "
        f"FedTarget={len(fed_target)} pts ({fed_target[-1]['value']}%), "
        f"10Y={len(dgs10)} pts ({dgs10[-1]['value']}%)"
    )

    # Compute 30Y Mortgage minus 10Y Treasury Spread (weekly aligned by nearest prior DGS10 date)
    dgs_sorted = sorted(dgs10, key=lambda x: x["date"])
    spread_series = []
    j = 0
    for p in m30:
        while j + 1 < len(dgs_sorted) and dgs_sorted[j + 1]["date"] <= p["date"]:
            j += 1
        if dgs_sorted and dgs_sorted[j]["date"] <= p["date"]:
            sp = round(p["value"] - dgs_sorted[j]["value"], 2)
            spread_series.append({
                "date": p["date"],
                "label": f"{p['date']} (30Y {p['value']}% vs 10Y {dgs_sorted[j]['value']}%)",
                "value": sp,
            })

    # Compute YoY changes for KPI cards
    def yoy_delta(series):
        if len(series) < 2:
            return None
        latest_ts = datetime.strptime(series[-1]["date"], "%Y-%m-%d").timestamp()
        target_ts = latest_ts - 365 * 86400
        closest = min(series, key=lambda p: abs(datetime.strptime(p["date"], "%Y-%m-%d").timestamp() - target_ts))
        return round(series[-1]["value"] - closest["value"], 2)

    print("[etl:mortgages] Fetching CFPB HMDA originated loans for all 50 states + DC...")
    hmda_states = []
    with ThreadPoolExecutor(max_workers=10) as pool:
        futs = {pool.submit(fetch_hmda_state, st, 2024): st for st in US_STATES}
        for fut in as_completed(futs):
            res = fut.result()
            if res:
                hmda_states.append(res)
    hmda_states.sort(key=lambda x: x["originations"], reverse=True)
    print(f"  -> HMDA loaded for {len(hmda_states)} states")

    latest_m30 = m30[-1]
    latest_m15 = m15[-1]
    latest_fed = fed_target[-1]
    latest_dgs10 = dgs10[-1]
    latest_spread = spread_series[-1] if spread_series else None
    latest_home = median_home[-1] if median_home else None

    # Example monthly payment on $400k loan (20% down on $500k home) at latest 30Y rate
    sample_pmt_30 = calc_monthly_payment(400_000, latest_m30["value"], 30)
    sample_pmt_15 = calc_monthly_payment(400_000, latest_m15["value"], 15)

    summary = {
        "synced_at": synced_at,
        "sources": [
            {"name": "Federal Reserve Bank of St. Louis (FRED — MORTGAGE30US, MORTGAGE15US, DFEDTARU, DGS10, MSPUS)", "url": "https://fred.stlouisfed.org/"},
            {"name": "Freddie Mac Primary Mortgage Market Survey (via FRED)", "url": "https://www.freddiemac.com/pmms"},
            {"name": "CFPB HMDA Public Data Browser API", "url": "https://ffiec.cfpb.gov/data-browser/"},
        ],
        "kpis": {
            "mortgage_30y": {
                "latest": latest_m30,
                "yoy_pts": yoy_delta(m30),
                "sample_monthly_400k": sample_pmt_30,
            },
            "mortgage_15y": {
                "latest": latest_m15,
                "yoy_pts": yoy_delta(m15),
                "sample_monthly_400k": sample_pmt_15,
            },
            "fed_target_upper": {
                "latest": latest_fed,
                "yoy_pts": yoy_delta(fed_target),
            },
            "treasury_10y": {
                "latest": latest_dgs10,
                "yoy_pts": yoy_delta(dgs10),
            },
            "mortgage_spread": {
                "latest": latest_spread,
                "yoy_pts": yoy_delta(spread_series),
            },
            "median_home_price": {
                "latest": latest_home,
            },
        },
        "series": {
            "mortgage_30y": m30,
            "mortgage_15y": m15,
            "fed_target_upper": fed_target,
            "fed_funds_monthly": fed_monthly,
            "treasury_10y": dgs10,
            "mortgage_spread": spread_series,
            "median_home_price": median_home,
        },
        "hmda_states": hmda_states,
    }

    with open(os.path.join(DATA_DIR, "mortgages_summary.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)

    print("[etl:mortgages] Done! Wrote data/mortgages_summary.json")


if __name__ == "__main__":
    main()
