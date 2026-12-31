# Phase 3 — Source Intelligence Dashboard and Collector's Workbench

## Source Intelligence Dashboard

The collection workspace now includes a source-by-source view built from the published `data/listings.json` snapshot. It exposes:

- eligible count reported by each source;
- discovered feed rows;
- retained unverified rows;
- excluded rows;
- collector status, message, last check, and last successful check;
- search, status/type filters, and sorting.

Counts are deliberately labeled by what they mean. Source-reported eligible counts can overlap between sources and are not presented as unique inventory totals. A successful fetch does not guarantee that every listing is currently available. Search shortcuts are not collected source records.

## Collector's Workbench

The workbench centralizes the official GitHub Actions links for marketplace collection, Pinterest matching, run history, and the source configuration. It also displays the latest published inventory size, source record count, snapshot timestamp, and qualified Pinterest match count.

The existing Marketplace Hunt Studio is loaded within the workbench, preserving its saved browser-local hunts, curated search kits, price cap, and direct links across twelve destinations.

### Manual operation

GitHub Pages is a static site and does not hold a privileged GitHub token. The workbench therefore opens the official Actions workflow page and explains how to press **Run workflow** there. It does not claim to dispatch a job itself. The normal scheduled collector remains hourly.

### Safety and data integrity

- No new scraper, proxy, paid API, or access-challenge bypass is introduced.
- Marketplace search destinations remain manual links, not collected inventory.
- Blocked or unconfigured providers remain visibly distinct.
- Browser-local saved hunts and manual listings are not silently promoted to the public inventory.
- The workbench reports the published snapshot; it does not imply a collection run is active just because the page was opened.
