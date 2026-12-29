# Attic Radar

**Public site:** https://rightpinkgirl1010.github.io/vint-discovery-engine/

Attic Radar is a photo-first vintage discovery dashboard and Frederick-area sale research map. The public site is hosted on GitHub Pages. Listing data and site assets published to Pages are public.

## What the website does

The dashboard has six main views:

| View | What it does |
|---|---|
| Overview | Shows current inventory, Pinterest-match progress, local sales, saved-find counts, source health and recent finds. |
| Finds | Searches and filters inventory by keyword, category, brand, marketplace, condition, photo availability and price range. Supports sorting and loading more cards. |
| Boards / Matches | Groups related discoveries around Bags Baby, Twinkle Toes, On Top and Bottom Bitches. Shows actual Pinterest image comparisons when qualified match data exists, and labels preliminary style suggestions separately. |
| Saved finds | Shows hearted listings and sale records. Uses the shared public list when its Worker is configured; otherwise saves are local to the current browser/device. |
| Sales | Shows dated local sale records supplied by the collector. The full interactive map is opened from the sale-map link. |
| Collection | Shows source status and marketplace search shortcuts. It also supports adding a manual listing, importing/exporting a JSON backup and removing manual entries. |

Listing cards can show source photos, prices, seller/source names, availability warnings, Pinterest reference photos and similarity evidence. A missing or broken photo is shown as unavailable; the site should not substitute an unrelated stock image. Use the original seller link to verify current price, condition and availability.

### Filters and manual entries

The Finds controls include text search, category, brand, marketplace, condition, photo availability, minimum/maximum price and sorting. **Clear filters** resets those controls. **Show more** reveals more results without changing the inventory.

Manual entries are separate from automatically collected listings. They are stored in the browser's local storage, can be exported as JSON, and can be imported on another browser/device. They are not uploaded into the public inventory. Do not put private information in a manual entry.

## Pinterest references and matching

The read-only Pinterest API importer is configured for these original boards:

- Outfits
- Twinkle Toes
- Bags Baby
- On Top
- Bottom Bitches

It excludes the **Baby Me** section. The importer needs a Pinterest OAuth access token with permission to read the account's boards and pins. An app/client key alone is not an access token.

Add one of these GitHub Actions repository secrets:

- `PINTEREST_ACCESS_TOKEN` (preferred)
- `PINTEREST_API_KEY_TOKEN`
- `PINTREST_API_KEY_TOKEN` (legacy spelling)

Never commit a token or paste it into chat. The importer is read-only. If the token is absent, invalid, expired or lacks access, the collector can still use the local `Pins/` images and permitted RSS reference feed; API access should be considered unverified until the collection log confirms authentication and imported images.

The Pinterest pipeline has two kinds of results:

1. **Preliminary style/archetype hints** compare listing photos with visual clusters and are discovery suggestions only. They are not confirmed Pinterest matches and must not count toward the qualified-match target.
2. **Qualified visual matches** compare a listing photo with Pinterest reference photos. The dashboard shows the reference image, board/section and similarity evidence when available. Similarity is not proof of authenticity, exact product identity or seller accuracy. Reused photos are flagged for verification.

The collector caps the Pinterest reference-photo set at 500 per run. Matching progress is checkpointed so unfinished listing photos can be processed by later runs. The matching button opens the GitHub Actions workflow page; starting a run there requires the repository's Actions permission. It is not an in-page background scraper.

Local images in `Pins/` (the folder name is case-insensitive) and permitted RSS references can supplement API references. Duplicate image fingerprints are deduplicated. Search shortcuts are links for the visitor to open; they are not evidence of an image match.

## Saved finds: shared list setup

The site can use a Cloudflare Worker and D1 database for one shared favorites list across visitors and devices. The Worker supports reading the list, saving/removing an item, and a health check.

To enable that shared list, add these GitHub Actions repository secrets:

- `CLOUDFLARE_API_TOKEN`
- `CLOUDFLARE_ACCOUNT_ID`

Then run **Actions → deploy-public-favorites → Run workflow**. The workflow creates or reuses the D1 database, applies the migration, deploys the Worker, checks its health endpoint and publishes the Worker URL in `data/favorites_config.json`. Keep the token private.

**Current setup status:** the repository's `data/favorites_config.json` is blank until that deployment completes. The latest deployment attempt skipped database creation and Worker deployment because the two Cloudflare secrets were not configured. With a blank API URL, saved finds use browser storage and are **device-only**, not shared with other visitors. The site labels that fallback. Once the Worker URL is published, the site loads the shared list and refreshes it for other visitors.

The default Worker CORS origin is the GitHub Pages site. If the website is moved to another domain, update the Worker's allowed-origin configuration as well.

## Marketplace collection and source rules

The scheduled collector uses configured public RSS/Atom feeds, permitted sources and optional official APIs. It reports status per source and preserves the last good inventory when a source is blocked, unavailable or returns no usable listings. A source's failure should not erase previously collected listings.

- **eBay:** rendered search-page collection is disabled after an HTTP 403. Only the official eBay Buy Browse API may be used. Production access is approval-based; developer credentials alone do not guarantee access. Optional secrets are `EBAY_CLIENT_ID` and `EBAY_CLIENT_SECRET`.
- **Other marketplaces:** a marketplace is automated only when its API/feed and the proposed access are authorized. Where access is restricted or not approved, Attic Radar uses direct search links or leaves that connector disabled. It does not bypass CAPTCHAs, login challenges, robots restrictions or access blocks.
- **Shop feeds:** public RSS/Atom feeds are configured in `sources.json`. Check the source's terms and robots rules before adding a new feed. Each source is isolated so one feed failure does not invalidate the others.
- **Mystery bundles:** opaque mystery boxes, blind bundles, random assortments and undocumented grab bags are excluded. A lot is retained only when its contents are clearly documented.
- **Zero-cost policy:** the active project does not depend on Scavio, Apify, SearchAPI.io, paid scraping credits, paid proxies or subscription search services. Free services still have fair-use limits, terms and outages.

Marketplace search shortcuts are user-operated pages, not automatically collected listings. A link appearing in Attic Radar does not mean that the destination marketplace has been scraped or approved for automated access.

## Local sale map

Open the separate **Sale map** page from the dashboard. It uses Leaflet and OpenStreetMap tiles, centered on Frederick, Maryland.

Map controls include:

- Radius: 10, 25, 50, 75 or 100 miles. The default is 75 miles.
- Sale type: all, estate, yard/garage or other.
- Dates: the default range is the last five years through the next 30 days. **Today** narrows the range to today through the next 30 days. **Last 5 years** restores the five-year range.
- Property context: an optional neighborhood-level heat layer based on public Census ACS estimates. Choose median household income or median owner-occupied home value. Housing-age shading is an area estimate, not a statement about a person or household.
- Parcel boundaries: an optional Frederick County GIS outline layer, limited to 1,000 returned shapes per request. Parcel outlines are boundaries, not listings or property-value estimates.

Only dated sale records with an appropriate public location are mapped. Full, publicly advertised street addresses can be geocoded through the U.S. Census Geocoder; explicitly named neighborhoods may be shown as approximate neighborhood centers. City-only or ZIP-only records are not assigned guessed pins. The map distinguishes upcoming, ongoing and completed events. Historical archive capture dates are not substituted for the event's sale date.

The map also displays public-data context when available: Frederick County/Maryland aggregate assessment summaries, Library of Congress newspaper discoveries and a National Weather Service forecast. These integrations are best-effort and may be unavailable. Newspaper publication dates are not sale dates. Census and assessment summaries are aggregated context, not individual appraisals, resident profiles or indicators of a household's contents or plans.

Estate-sale directories, Craigslist, auctions and other sources without an authorized feed/API are shown as direct search links. They are not crawled. See [docs/SALE-DISCOVERY.md](docs/SALE-DISCOVERY.md) and [docs/FREE_COLLECTION_POLICY.md](docs/FREE_COLLECTION_POLICY.md).

## Collection workflow

The `collect` workflow runs on its schedule and can also be started manually from GitHub Actions. In broad order, it:

1. Runs the Python and browser interaction tests.
2. Collects marketplace/feed listings and publishes the first inventory checkpoint.
3. Runs the quick Pinterest archetype pass when its prerequisites are available.
4. Processes qualified Pinterest photo matches and saves matching progress.
5. Enriches the inventory with permitted historical and public-data research.
6. Builds and deploys the GitHub Pages site.

The workflow has a bounded runtime. A green workflow proves that its configured steps passed, not that every third-party source returned new listings. A source may legitimately report `blocked`, `unavailable`, `not_configured`, `empty` or `stale`. Check the source report in the Collection view and the Actions run log for the reason.

GitHub may disable scheduled workflows in a public repository after 60 days without repository activity. If that happens, re-enable the workflow under **Actions**.

## Project structure

```
.github/workflows/
  collect.yml                 collection, tests and Pages deployment
  deploy-pages.yml            Pages deployment
  deploy-favorites.yml        optional Cloudflare shared-favorites setup
  match-pinterest.yml         Pinterest matching workflow
  tests.yml                   automated test suite
  feature-tests.yml           tests, Python compilation and JS syntax checks

data/
  listings.json               collected inventory and source status
  featured.json               curated listings and marketplace search links
  local_sales.json            dated local sale events
  geocoded_sales.json         geocoded public sale locations
  historical_sales.json       historical archive discoveries
  public_sources.json         public-data context and forecast
  local_directory.json        local shop directory
  favorites_config.json       optional shared favorites Worker URL

Pins/                         local Pinterest reference photos and sections
pinterest/
  api.py                      read-only Pinterest API importer
  archetypes.py               visual archetype helpers
worker/
  favorites.mjs               shared favorites API
  migrations/                 D1 schema
location/                     geocoding, sale events and public context
resale_live_app/              separate manual-search finder prototype
tests/                        Python and browser interaction tests

collector.py                  collection pipeline
connectors.py                 feed/source normalization
matching.py                   image-to-image matching
archetype_matcher.py           preliminary visual archetype pass
historical_sales.py            Wayback/Common Crawl research
research.py                   public research feeds
map.html                      interactive sale map
index.html                    main dashboard
privacy.html                  privacy information
sources.json                  configured source feeds and search terms
README.md                     project guide
```

## Tests and verification

Run the full offline test suite from the repository root:

```bash
python -m pip install requests numpy pillow playwright
python -m playwright install --with-deps chromium
python -m unittest discover -s tests -v
python -m compileall -q archetype_matcher.py collector.py depop.py connectors.py marketplace_collectors.py matching.py location pinterest resale_live_app tests
```

The browser tests exercise dashboard navigation, search and filters, sorting, loading more cards, saves, detail dialogs, board controls, manual add/import/export/remove, exclusion rules, and map filters/layers. The shared-favorites test uses two independent browser contexts against a mocked Worker; it verifies the integration path without claiming the real Cloudflare service is deployed.

Automated tests do not prove that a real Pinterest token, eBay approval, Cloudflare credentials, GIS service, RSS provider or live marketplace is currently available. Those require live checks with the relevant authorized account/configuration. The collector should not be described as fully verified until the latest collection workflow completes and its logs confirm the configured integrations.

## Privacy and safety

The GitHub Pages site and its published data are public. Do not commit passwords, access tokens, private addresses, or personal data. Secrets belong only in GitHub Actions secrets. Map layers use public aggregate context and publicly advertised sale locations; they must not be used to profile residents or infer whether a household is likely to move or sell. Review the [privacy page](privacy.html) before sharing the site.
