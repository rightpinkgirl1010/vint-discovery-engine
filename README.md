# Attic Radar

Attic Radar is a free vintage and resale discovery dashboard for finding clothing, accessories, estate sales, and local sale opportunities. It combines configured marketplace feeds, historical public archives, public-data context, and optional Pinterest visual matching in a static GitHub Pages site.

**Live site:** [https://rightpinkgirl1010.github.io/vint-discovery-engine/](https://rightpinkgirl1010.github.io/vint-discovery-engine/)

## Features

- Marketplace discovery from configured RSS and Atom feeds
- Deal-focused listings with search, filters, saved finds, ratings, and browser-local notes
- Pinterest references from a read-only API token, local image folders, and a public RSS feed
- Preliminary style hints kept separate from qualified image-to-image matches
- A persistent Pinterest matching queue that resumes through GitHub Actions
- A local and historical sale map with date-range controls
- Historical sale research through the Internet Archive and Common Crawl
- Public-data context from the U.S. Census, Frederick County GIS, Maryland Open Data, the Library of Congress, and the National Weather Service
- Browser-local preferences, saved items, and manual finds
- A $0 collection policy: no paid scraping credits, paid proxies, or subscription search providers

## Project layout

```
index.html                         Main discovery dashboard
map.html                           Local and historical sales map
privacy.html                       Privacy policy
sources.json                       Configured RSS/Atom feeds and source settings
collector.py                       Collection entry point and staged workflow
marketplace_collectors.py          Marketplace and feed collectors
marketplace_catalog.py             Listing catalog and normalization helpers
connectors.py                      Source normalization and shared filtering
depop.py                           Depop collector module (disabled pending authorization)
archetype_matcher.py                Preliminary Pinterest style-hint matching
matching.py                         Image-to-image matching
pinterest/                          Pinterest API and archetype integrations
listing_model.py                    Listing normalization and ranking models
historical_sales.py                 Wayback and Common Crawl historical discovery
location/                           Geocoding and public-data helpers
data/                               Generated listings and public-data snapshots
Pins/ or pins/                      Optional local Pinterest reference images
resale_live_app/                    Standalone resale discovery interface
.github/workflows/                  Collection, matching, testing, and Pages workflows
tests/                              Python unit and integration tests
docs/FREE_COLLECTION_POLICY.md      $0 collection and archive policy
```

## Data flow

1. GitHub Actions runs `collector.py` hourly and when relevant project files change on `main`.
2. The marketplace stage refreshes configured RSS/Atom feeds and any separately enabled source whose automated access is authorized.
3. A successful, non-empty marketplace snapshot is saved before the slower research stage begins. An empty checkpoint does not replace the previous saved inventory.
4. The marketplace checkpoint is published to GitHub Pages so refreshed listings can appear before the rest of the work finishes.
5. The fast Pinterest lane creates preliminary style hints from listing attributes and Pinterest reference descriptors. These are suggestions, not confirmed visual matches.
6. The research stage adds eligible historical-archive and public-data context.
7. The image-matching stage compares listing photos with Pinterest reference photos and saves progress so unfinished work can resume.
8. The completed snapshot is published to GitHub Pages. A separate hourly Pinterest workflow can also advance the remaining matching queue.

A successful workflow run means the workflow completed. It does not mean every source returned new listings or that every listing has a photo or Pinterest match. Check the site's source status and matching progress for those details.

## Source status and collection limits

The project keeps previous successful data when a source is unavailable or blocked. Source failures are isolated where possible and reported in the collection status; a failed source must not be treated as an empty successful result.

Automated marketplace search-page collection is not enabled by default. In the current `sources.json` configuration:

- **Depop, Poshmark, Mercari, and Vinted** are disabled pending verifiable written authorization for automated search-page collection.
- **eBay** automated search-page collection is disabled after the public search page returned HTTP 403. The collector must not retry or bypass that block. No eBay collection is enabled in the current source configuration.
- Configured RSS/Atom shop feeds are the primary active marketplace collection sources.

No paid scraping, proxy, or subscription search service is configured. Free public services still have usage limits and terms. The collector must not bypass authentication, robots restrictions, access challenges, or published terms.

See [docs/FREE_COLLECTION_POLICY.md](docs/FREE_COLLECTION_POLICY.md) for the full collection policy and source requirements.

## Pinterest matching

Pinterest references can come from:

- A read-only Pinterest API token stored as the GitHub Actions secret `PINTEREST_ACCESS_TOKEN`
- GitHub-hosted reference images in `Pins/` or `pins/`
- The configured public Pinterest RSS feed as a supplemental source

The matching process has two distinct lanes:

**Preliminary style hints**

The fast lane groups Pinterest pin metadata into section-level style descriptors and compares listing attributes with those descriptors. These hints help with discovery, but they do not create qualified `pinMatches`, count as image-to-image matches, or prove that an item is the same product as a reference.

**Image-to-image matching**

The slower lane uses CLIP image embeddings to compare listing photos with the available Pinterest reference photos. It processes work in bounded batches, records per-photo progress and fingerprints, and resumes unfinished photos on a later scheduled or manual run. The dedicated `match-pinterest.yml` workflow runs hourly when work and references are available, and can also be started manually from GitHub Actions.

Similarity scores are not proof of authenticity, brand identity, or an exact product match. Reused seller or reference images should be checked manually. A reference image with no readable matching text may not be identifiable by a text-based exclusion rule.

## Local development

### Prerequisites

- Python 3.12
- `pip`
- Optional CPU PyTorch and sentence-transformer dependencies for visual matching

### Install and test

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

Serve the static site locally:

```bash
python -m http.server 8000
```

Open [http://localhost:8000/](http://localhost:8000/).

Run individual collection stages when their dependencies and configuration are available:

```bash
COLLECT_STAGE=marketplace python -u collector.py
COLLECT_STAGE=research python -u collector.py
COLLECT_STAGE=match python -u collector.py
```

## GitHub Actions setup

In the repository, open **Settings > Pages** and set the source to **GitHub Actions**.

The main workflows are:

- `.github/workflows/collect.yml` - hourly collection, staged publishing, and final Pages deployment
- `.github/workflows/match-pinterest.yml` - hourly and manual Pinterest matching queue progress
- `.github/workflows/tests.yml` and `.github/workflows/feature-tests.yml` - automated tests
- `.github/workflows/deploy-pages.yml` - separate Pages deployment workflow

Optional repository secrets:

- `PINTEREST_ACCESS_TOKEN` - read-only Pinterest API access
- `GEOAPIFY_API_KEY` - optional fallback geocoding for unresolved public addresses

Store credentials only in GitHub Actions secrets. Never put tokens or private keys in website JavaScript, public JSON files, or source code. The current collector does not require eBay credentials.

## Configuration

- **Marketplace feeds and source settings:** `sources.json`
- **Pinterest feed and collection behavior:** `collector.py`
- **Preliminary style descriptors:** `archetype_matcher.py` and `pinterest/archetypes.py`
- **Image matching:** `matching.py` and the `pinterest/` package
- **Dashboard search shortcuts and brand settings:** `index.html`
- **Map behavior and overlays:** `map.html`
- **Historical collection policy:** `docs/FREE_COLLECTION_POLICY.md`

User-configured name and brand exclusions are applied during collection and filtering so excluded results are not intentionally retained or shown as matches.

## Data and privacy

The deployed website and its generated listing data are public because GitHub Pages serves a public static site. Browser preferences, saved items, ratings, notes, and manual finds are stored in that browser's local storage; they are not uploaded to a project account database.

Do not publish private photographs, personal documents, credentials, or confidential listing information. Read the [privacy policy](privacy.html) before using or sharing the site.

## Testing

Run the full Python test suite with:

```bash
python -m unittest discover -s tests -v
```

The tests cover collectors, source policy, feed parsing, listing normalization, historical data, public-data integrations, property context, location handling, Pinterest matching, and frontend syntax.

## License

This project does not currently include a license file. Add a license before reuse or redistribution if you intend to grant reuse permissions.
