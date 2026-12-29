#!/usr/bin/env python3
from __future__ import annotations
"""
Deterministic ETL for Kartesyo /recalls/ vertical.
Sources (100% public-domain U.S. government open data):
  1. openFDA Enforcement API (Food, Drug, Medical Device recalls + 10-year monthly count time series)
  2. U.S. CPSC SaferProducts REST API (Consumer product recalls)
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


def fetch_json(url: str, timeout: int = 25):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return s[:64] or "unknown"


def fmt_fda_date(raw: str) -> str:
    s = (raw or "").strip()
    if len(s) == 8 and s.isdigit():
        return f"{s[:4]}-{s[4:6]}-{s[6:8]}"
    return s[:10]


def fetch_openfda_monthly_counts(category: str):
    """Use openFDA native count aggregation on recall_initiation_date (1 fast call per category)."""
    url = f"https://api.fda.gov/{category}/enforcement.json?count=recall_initiation_date"
    try:
        res = fetch_json(url)
    except Exception as e:
        print(f"[warn] openFDA count {category} failed: {e}")
        return {}
    monthly = defaultdict(int)
    for item in res.get("results", []):
        t = str(item.get("time") or "")
        if len(t) >= 6 and t[:6].isdigit():
            ym = f"{t[:4]}-{t[4:6]}"
            if ym >= "2018-01":
                monthly[ym] += int(item.get("count") or 0)
    return dict(monthly)


def fetch_openfda_recent(category: str, limit: int = 100):
    url = f"https://api.fda.gov/{category}/enforcement.json?sort=recall_initiation_date:desc&limit={limit}"
    try:
        res = fetch_json(url)
    except Exception as e:
        print(f"[warn] openFDA recent {category} failed: {e}")
        return [], 0
    total = res.get("meta", {}).get("results", {}).get("total", 0)
    items = []
    for r in res.get("results", []):
        firm = (r.get("recalling_firm") or "").strip()
        if not firm:
            continue
        date_iso = fmt_fda_date(r.get("recall_initiation_date") or r.get("report_date") or "")
        items.append({
            "source": "FDA",
            "category": category.capitalize(),
            "record_id": f"FDA-{r.get('event_id') or r.get('recall_number') or ''}",
            "recall_number": (r.get("recall_number") or "").strip(),
            "firm": firm,
            "firm_slug": slugify(firm),
            "classification": (r.get("classification") or "Unclassified").strip(),
            "status": (r.get("status") or "").strip(),
            "date": date_iso,
            "state": (r.get("state") or "").strip().upper(),
            "reason": (r.get("reason_for_recall") or "").strip()[:360],
            "product": (r.get("product_description") or "").strip()[:280],
            "distribution": (r.get("distribution_pattern") or "").strip()[:200],
            "url": "https://www.accessdata.fda.gov/scripts/ires/index.cfm",
        })
    return items, total


def fetch_cpsc_recent(start_date: str = "2024-01-01"):
    params = urllib.parse.urlencode({"format": "json", "RecallDateStart": start_date})
    url = f"https://www.saferproducts.gov/RestWebServices/Recall?{params}"
    try:
        rows = fetch_json(url, timeout=30)
    except Exception as e:
        print(f"[warn] CPSC fetch failed: {e}")
        return [], {}
    items = []
    monthly = defaultdict(int)
    for r in rows:
        date_iso = (r.get("RecallDate") or "")[:10]
        if len(date_iso) >= 7:
            monthly[date_iso[:7]] += 1
        mfrs = r.get("Manufacturers") or r.get("Importers") or []
        firm = ""
        if isinstance(mfrs, list) and mfrs:
            firm = (mfrs[0].get("Name") or "").strip()
        if not firm or firm.lower().startswith("sold online"):
            title_head = (r.get("Title") or "").split("Recalls")[0].strip()
            firm = title_head[:80] if title_head and not title_head.lower().startswith("sold") else "Consumer Brand"
        hazards = "; ".join(h.get("Name", "") for h in (r.get("Hazards") or []) if h.get("Name"))
        products = "; ".join(p.get("Name", "") for p in (r.get("Products") or []) if p.get("Name"))
        items.append({
            "source": "CPSC",
            "category": "Consumer Product",
            "record_id": f"CPSC-{r.get('RecallNumber') or r.get('RecallID')}",
            "recall_number": str(r.get("RecallNumber") or r.get("RecallID") or ""),
            "firm": firm,
            "firm_slug": slugify(firm),
            "classification": "CPSC Safety Recall",
            "status": "Active",
            "date": date_iso,
            "state": "US",
            "reason": (hazards or r.get("Description") or "").strip()[:360],
            "product": (products or r.get("Title") or "").strip()[:280],
            "distribution": "Nationwide / Retail",
            "url": (r.get("URL") or "https://www.cpsc.gov/Recalls").strip(),
        })
    return items, dict(monthly)


def main():
    synced_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    print("[etl:recalls] Fetching openFDA monthly counts & recent enforcement records...")
    food_m = fetch_openfda_monthly_counts("food")
    drug_m = fetch_openfda_monthly_counts("drug")
    device_m = fetch_openfda_monthly_counts("device")

    food_recent, food_total = fetch_openfda_recent("food", limit=100)
    drug_recent, drug_total = fetch_openfda_recent("drug", limit=100)
    device_recent, device_total = fetch_openfda_recent("device", limit=100)

    print("[etl:recalls] Fetching CPSC consumer product recalls...")
    cpsc_recent, cpsc_m = fetch_cpsc_recent(start_date="2024-01-01")

    # Combine monthly timeline (2018 -> last complete/reporting month, excluding lagged partial current month)
    all_months = sorted(set(food_m.keys()) | set(drug_m.keys()) | set(device_m.keys()))
    max_ym = datetime.now(timezone.utc).strftime("%Y-%m")
    all_months = [m for m in all_months if "2018-01" <= m < max_ym]

    monthly_series = []
    for ym in all_months:
        f_cnt = food_m.get(ym, 0)
        d_cnt = drug_m.get(ym, 0)
        v_cnt = device_m.get(ym, 0)
        c_cnt = cpsc_m.get(ym, 0)
        total_cnt = f_cnt + d_cnt + v_cnt
        monthly_series.append({
            "date": f"{ym}-01",
            "label": ym,
            "value": total_cnt,
            "food": f_cnt,
            "drug": d_cnt,
            "device": v_cnt,
            "cpsc": c_cnt,
        })
    # Trim trailing reporting-lag months that have < 15 total FDA records
    while len(monthly_series) > 12 and monthly_series[-1]["value"] < 15:
        monthly_series.pop()

    combined_recent = sorted(
        food_recent + drug_recent + device_recent + cpsc_recent[:150],
        key=lambda x: x["date"],
        reverse=True,
    )

    # Group by brand/firm for programmatic /recalls/brand/<slug>/ pages
    brand_map = defaultdict(list)
    for item in combined_recent:
        brand_map[item["firm_slug"]].append(item)

    brands = []
    for slug, items in brand_map.items():
        items_sorted = sorted(items, key=lambda x: x["date"], reverse=True)
        class1 = sum(1 for x in items_sorted if x["classification"].strip() == "Class I")
        # Monthly count series for brand
        bm = defaultdict(int)
        for x in items_sorted:
            if len(x["date"]) >= 7:
                bm[x["date"][:7]] += 1
        series = [
            {"date": f"{m}-01", "label": m, "value": c}
            for m, c in sorted(bm.items())
        ]
        brands.append({
            "slug": slug,
            "name": items_sorted[0]["firm"],
            "recall_count": len(items_sorted),
            "class_i_count": class1,
            "latest_date": items_sorted[0]["date"],
            "categories": sorted({x["category"] for x in items_sorted}),
            "sources": sorted({x["source"] for x in items_sorted}),
            "series": series,
            "recalls": items_sorted[:30],
        })

    brands.sort(key=lambda b: (b["class_i_count"], b["recall_count"], b["latest_date"]), reverse=True)
    top_brands = brands[:80]

    class_i_recent = [r for r in combined_recent if r["classification"].strip() == "Class I"]

    summary = {
        "synced_at": synced_at,
        "sources": [
            {"name": "U.S. FDA openFDA Enforcement Reports API", "url": "https://open.fda.gov/"},
            {"name": "U.S. CPSC SaferProducts Recalls API", "url": "https://www.cpsc.gov/Recalls"},
        ],
        "totals": {
            "fda_food_archive": food_total,
            "fda_drug_archive": drug_total,
            "fda_device_archive": device_total,
            "cpsc_since_2024": len(cpsc_recent),
            "recent_class_i_count": len(class_i_recent),
        },
        "monthly_series": monthly_series,
        "class_i_alerts": class_i_recent[:20],
        "recent_recalls": combined_recent[:120],
    }

    with open(os.path.join(DATA_DIR, "recalls_summary.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)
    with open(os.path.join(DATA_DIR, "recalls_brands.json"), "w", encoding="utf-8") as fh:
        json.dump({"synced_at": synced_at, "brands": top_brands}, fh, indent=2)

    print(
        f"[etl:recalls] Done! {len(monthly_series)} months, "
        f"{len(combined_recent)} recent records, {len(top_brands)} brand pages."
    )


if __name__ == "__main__":
    main()
