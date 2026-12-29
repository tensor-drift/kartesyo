# Kartesyo (`kartesyo.com`)

High-performance, mobile-first public-data change tracker built with **Astro 7 (static output)**, **Tailwind CSS v4**, zero-dependency **Robinhood-style interactive SVG charts**, and **deterministic Python ETL pipelines** backed exclusively by official U.S. public-domain open data APIs.

## Local Development & Preview

```bash
npm run dev       # Start Astro dev server
npm run build     # Build all static HTML pages, sitemap-index.xml, and rss.xml into dist/
npm run preview   # Preview the compiled production static build locally
```

## Deterministic Data Pipeline (`etl/`)

Refresh live public-domain data (BLS Auto Insurance CPI, Texas TDI Home & Auto Rate Filings, OpenFEMA v3 NFIP Flood Claims, openFDA Enforcement API, and CPSC SaferProducts API) and rebuild the static site in one command:

```bash
npm run etl
```

To run only the data fetchers and weekly blog brief generator without rebuilding:

```bash
npm run etl:data
```

### Automating Locally (macOS `cron` example)

Run daily at 6:00 AM and deploy updated static assets:

```cron
0 6 * * * cd /Users/alessandrochetta/kartesyo && /bin/bash etl/run_all.sh >> etl.log 2>&1
```

## Cloudflare Workers Static Assets Deployment

Configured via `wrangler.jsonc` (`assets.directory = "./dist"`):

```bash
npm run cf:dev    # Test locally inside Cloudflare Workers runtime
npm run deploy    # Build & deploy static assets to Cloudflare edge
```

Or connect this GitHub repository directly in the Cloudflare Dashboard (Build command: `npm run build`, Output directory: `dist`) and point `kartesyo.com` DNS to Cloudflare.
