# Phase 3 — Source Intelligence Dashboard and Collector's Workbench

## Source Intelligence Dashboard

The collection workspace now includes a source-by-source view built from the published `data/listings.json` snapshot. It exposes eligible count reported by each source, discovered feed rows, retained unverified rows, excluded rows, collector status and message, last check, and last successful check. Users can search, filter by status/source type, and sort the report.

Counts are labeled by what they mean. Source-reported eligible counts can overlap between sources and are not presented as unique inventory totals. A successful fetch does not guarantee every listing is currently available. Search shortcuts are not collected source records.

## Collector's Workbench

The workbench centralizes official GitHub Actions links for marketplace collection, Pinterest matching, run history, and source configuration. It also displays the latest published inventory size, source record count, snapshot timestamp, and qualified Pinterest match count.

The existing Marketplace Hunt Studio is loaded within the workbench, preserving browser-local saved hunts, curated search kits, price caps, and direct links across twelve destinations.

### Manual operation

GitHub Pages is a static site and does not hold a privileged GitHub token. The workbench opens the official Actions workflow page and explains how to press **Run workflow** there. It does not claim to dispatch a job itself. The normal scheduled collector remains hourly.

### Safety and data integrity

- No new scraper, proxy, paid API, or access-challenge bypass is introduced.
- Marketplace search destinations remain manual links, not collected inventory.
- Blocked or unconfigured providers remain visibly distinct.
- Browser-local saved hunts and manual listings are not silently promoted to public inventory.
- The workbench reports the published snapshot; it does not imply a collection run is active merely because the page was opened.
