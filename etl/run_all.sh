#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

echo "=== [1/5] Fetching Mortgages & Fed Interest Rates (FRED + CFPB HMDA) ==="
python3 etl/fetch_mortgages.py

echo "=== [2/5] Fetching Insurance Open Data (BLS, Texas TDI, OpenFEMA) ==="
python3 etl/fetch_insurance.py

echo "=== [3/5] Fetching Recall Open Data (openFDA, CPSC) ==="
python3 etl/fetch_recalls.py

echo "=== [4/5] Generating Weekly Blog Data Brief ==="
python3 etl/generate_weekly_brief.py

echo "=== [5/5] Building Static Astro Site ==="
npm run build

echo "=== Done! Static build ready in dist/ ==="
