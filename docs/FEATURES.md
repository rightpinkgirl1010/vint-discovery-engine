# Attic Radar feature status

This file describes the behavior present in the current repository. It separates implemented UI from features that still depend on credentials, local files, or a third-party source. A green offline test suite does not prove that a remote provider will return data.

For the intended product and the acceptance standard, see [PRODUCT_VISION.md](PRODUCT_VISION.md).

## Implemented in the repository

### Discovery and inventory
- Discover page with live data-derived counts, listing cards, image-first ordering, quick category filters, and refresh.
- Shop all page with text search, category, brand, marketplace, condition, min/max price, photo-status filters, sorting, and clear-filters control.
- Listing details and open-original-seller links.
- Manual listing entry plus JSON import/export and removal. Manual entries are browser-local.
- Shared search configuration UI. Its current filters affect the inventory displayed in that browser. ZIP/radius values are saved as configuration/export context; they do not automatically rewrite the scheduled collector's query list.
- Source status cards expose successful, blocked, unavailable, and not-configured states instead of inventing successful results.
- Listing filters enforce configured name/brand exclusions and the documented opaque mystery-bundle rules before publishing/matching.

### Pinterest references and visual matching
- The local image index recognizes direct images in the five original board folders plus the WrightCountryQue folder, and verifies nested gallery-dl account paths against the expected account.
- Folder scanning supports direct board folders and nested gallery-dl account paths, hashes images for de-duplication, ignores non-image files, and excludes Baby Me paths/metadata.
- `sync_pins.ps1` targets those five board URLs plus the WrightCountryQue profile URL. It relies on a local gallery-dl installation; it does not bypass access restrictions.
- `pinterest_pin_sync.py` builds a manifest from approved images actually present under `Pins/` and one scoped public Outfits RSS feed after checking robots.txt. Its shared path parser is also used by the collector when manifest entries are missing.
- The read-only Pinterest API importer is restricted to the five named original boards visible to the configured OAuth token. WrightCountryQue is handled by the dedicated local folder and gallery-dl path, not by importing every board on the API account.
- The matching pipeline supports a preliminary visual-archetype lane and a separate full image-to-image lane. Only qualified image-to-image results are eligible to count as confirmed Pinterest matches.
- Listing match records can retain the board name, reference image, source URL, similarity, and evidence/quality flags.
- Matching is batched and resumable. The matching workflow runs on a schedule and can be started manually.

### Marketplace search directory
- 311 curated vintage/resale search terms are linked across eBay, Mercari, and Depop (933 live search links total).
- Search terms can be filtered by text/topic and marketplace; the directory shows a bounded first page with a show-all control.
- A custom query opens live searches on all three sites.
- These are manual links, not imported listings; they do not increase inventory counts.

### Saved finds
- One public shared favorites list stored in Cloudflare Workers KV through the `attic-radar-api` Worker.
- A heart click calls the Cloudflare Worker to save or remove a listing for everyone; visitors do not need to sign in.
- Cloudflare KV stores shared saves and notification read state. The browser polls for changes; KV is eventually consistent, not transactional. The old Firebase document is read only as a one-time migration source when the KV list is first initialized. `data/favorites.json` can seed a new KV list.
- Manual browser-only entries cannot be added to the public list unless they become part of the public inventory.

### Sales map and public context
- Separate Local sales view and `map.html` page.
- Map filters for radius, sale type, date range, Today, and Last 5 years. The map defaults to 75 miles and offers 10, 25, 50, 75, and 100 miles.
- Current, historical, local, and geocoded sale snapshots are merged by event identity.
- Publicly advertised full addresses can be geocoded; named neighborhoods can be shown as approximate bullseyes. Withheld, city-only, or ZIP-only addresses must not receive guessed pins.
- Upcoming, ongoing, and completed events have distinct marker states.
- Optional aggregate Census/ACS neighborhood context, a public parcel-boundary overlay, Library of Congress newspaper discoveries, and National Weather Service forecast context.
- Sale source links and historical archive provenance are presented separately from confirmed sale-event fields.

### Source intelligence and collector operations
- Source Intelligence Dashboard summarizes source-reported eligible counts, discovered rows, retained unverified rows, exclusions, status messages, and last-check/last-success timestamps; source records can be searched, filtered, and sorted.
- Collector's Workbench centralizes official collection/matching workflow links, run history, source configuration, and published snapshot diagnostics.
- The existing Marketplace Hunt Studio is mounted inside the workbench with browser-local saved hunts and twelve direct marketplace search destinations.
- GitHub Actions manual runs remain an explicit user action on GitHub; the static site does not contain a privileged dispatch token or pretend to start a run.
- See [Phase 3 Operations](PHASE-3-OPERATIONS.md).

### Workflows and safeguards
- Scheduled collection saves valid marketplace inventory before slower matching/research work.
- Empty collection output must not replace a previously saved non-empty inventory checkpoint.
- Individual source failures are isolated and reported.
- GitHub Pages deployment is handled through Actions.
- `tests/` contains unit, fixture-based browser, collector, source, matching, sale-map, and shared-favorites checks.
- `docs/FREE_COLLECTION_POLICY.md` documents the $0 collection and no-bypass rules.

## Requires configuration or files

| Feature | What is still required |
|---|---|
| Pinterest API board import | A valid read-only OAuth access token with permission to read the account containing the five allowlisted original boards. |
| Local Pinterest photo matching on Pages | The approved reference images must exist in the Git repository under `Pins/` or `pins/`. A folder that exists only on someone's laptop is invisible to GitHub Actions. Committed images are public. |
| Full image-match coverage | A successful collector/matching run, usable listing photos, usable reference photos, and enough runtime/batch runs to process the queue. |
| eBay Browse API | Approved production access plus `EBAY_CLIENT_ID` and `EBAY_CLIENT_SECRET` secrets. Without them, the source remains not configured or blocked. |
| Geoapify fallback | Optional `GEOAPIFY_API_KEY`; Census geocoding is attempted first. |
| Shared saved finds | The free Cloudflare Worker and its `ATTIC_KV` namespace must be deployed. The existing Firebase document is a one-time migration source only. |
| Current local sales | Fresh, public, dated events from configured feeds or records; manual directory links are not collected events. |

## Intentionally manual or not guaranteed

- EstateSales.NET, EstateSales.org, AuctionZip/HiBid, Craigslist, newspaper classifieds, and other directory links are user-operated search destinations unless an authorized feed/API is explicitly configured.
- Depop and Etsy must not be scraped or automated without documented authorization and a permitted provider interface. Etsy automation is disabled in `sources.json`.
- There is no promise of exhaustive marketplace coverage or a guaranteed number of new listings per run. The marketplace directory is a curated link catalog, not an automatic listing collector.
- The site does not perform reverse-image searches across every external marketplace.
- Multi-photo estate-sale gallery ingestion and sale-level visual matching are not a complete feature.
- The local search-settings UI does not yet control the scheduled collector's remote marketplace query list.
- Public ACS/parcel data is aggregate context only. It does not identify a household or predict whether someone will move, die, or sell.

## Acceptance checks

A release candidate should meet all of these before being called ready:

1. `python -m unittest discover -s tests -v` passes.
2. The `feature-tests` workflow passes Python compilation and website JavaScript syntax checks.
3. Playwright smoke tests cover the real navigation, filters, sort, listing details, board filters, source links, manual imports/exports, and shared-save request UI.
4. Every visible control either works or is clearly disabled with an explanation. No button should claim an action it cannot perform.
5. Empty, blocked, stale, and unavailable source states are distinguishable from successful live collection.
6. The website and map load on desktop and phone widths without clipped controls or unusable navigation.
7. Withheld addresses stay null and unpinned across all published sale snapshots.
8. No unapproved paid source, scraping bypass, hidden credential, or unverified location is introduced.
9. A real Pages deployment completes after merging; a passing test run alone is not deployment verification.
10. The published page is checked after deployment against the deployed `main` commit and current data snapshots.
