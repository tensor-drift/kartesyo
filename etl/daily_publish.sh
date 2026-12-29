#!/usr/bin/env bash
set -euo pipefail

export PATH="/Users/alessandrochetta/.nvm/versions/node/v22.22.2/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export HOME="/Users/alessandrochetta"

REPO="/Users/alessandrochetta/kartesyo"
LOG_DIR="$REPO/logs"
LOCK_FILE="/tmp/kartesyo-daily-etl.lock"
mkdir -p "$LOG_DIR"

# Prevent overlapping runs
if [ -f "$LOCK_FILE" ]; then
  if kill -0 "$(cat "$LOCK_FILE" 2>/dev/null)" 2>/dev/null; then
    echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] Another Kartesyo ETL run is active; exiting."
    exit 0
  fi
fi
echo $$ > "$LOCK_FILE"
trap 'rm -f "$LOCK_FILE"' EXIT

cd "$REPO"
echo "================================================================"
echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] Starting Kartesyo daily ETL + publish"

python3 etl/fetch_mortgages.py
python3 etl/fetch_insurance.py
python3 etl/fetch_recalls.py
python3 etl/generate_weekly_brief.py

npm run build

# Commit & push to GitHub only when data snapshots actually changed
if [ -n "$(git status --porcelain data/)" ]; then
  git add data/
  git commit -m "chore(data): daily public-data refresh ($(date -u +%Y-%m-%d))"
  git push origin main
  echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] Pushed updated data snapshots to GitHub"
else
  echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] No data snapshot diff; skipping Git commit"
fi

# Deploy static assets to Cloudflare Workers (kartesyo.com)
npx wrangler deploy

# Ping IndexNow so Bing / ChatGPT Search / AI crawlers re-index fresh daily numbers immediately
python3 etl/ping_indexnow.py
echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] Kartesyo daily publish complete!"
