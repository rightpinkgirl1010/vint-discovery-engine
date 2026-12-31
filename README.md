# Attic Radar

**Live site:** https://rightpinkgirl1010.github.io/vint-discovery-engine/

Attic Radar is a free, image-first vintage discovery dashboard paired with a Frederick-area public sale map. It combines permitted resale feeds, Pinterest style references, visual listing matches, shared saved finds, local estate/yard-sale information, and source-health reporting.

The original product requirements and completion criteria are in [docs/PRODUCT_VISION.md](docs/PRODUCT_VISION.md). The current implementation matrix is in [docs/FEATURES.md](docs/FEATURES.md).

## What the site contains

| Area | What it does |
|---|---|
| **Discover** | Shows the latest collected finds, source/update status, discovery counts, and quick category filters. |
| **Shop all** | Searches and filters the collected inventory by text, category, brand, marketplace, condition, price range, and photo availability. Listings can be sorted by match, deal, date, price, or score. |
| **Board matches** | Groups inventory by the five named style boards and the WrightCountryQue reference group. Preliminary style affinity is labeled separately from confirmed image-to-image matches. |
| **Pinterest refs** | Shows the reference-image library available to the published build. |
| **Saved finds** | One live public list backed by the Cloudflare Worker + KV; heart clicks sync for everyone without visitor GitHub accounts. |
| **Local sales** | Shows public sale events and local source directories, with a separate full map at `map.html`. The map includes an Estate Intelligence Scanner that ranks public sales by category evidence, under-described cleanout language, lot signals, source photos and logistics, plus a Visual Discovery Lab that surfaces CLIP-inferred visual attributes on marketplace listings and compares permitted estate-sale gallery photos with Pinterest references. See [Estate Intelligence](docs/ESTATE-INTELLIGENCE.md) and [Visual Discovery](docs/ESTATE-VISUAL-DISCOVERY.md). |
| **Collection control** | The Source Intelligence Dashboard reports per-source status, eligible/discovered/retained/excluded counts, and last-check history. Collector’s Workbench centralizes official collection and Pinterest-matching workflow links, published snapshot diagnostics, and the saved Marketplace Hunt Studio. The marketplace radar contains 529 curated search phrases and 4,494 direct live-search links across twelve resale destinations. See [Phase 3 Operations](docs/PHASE-3-OPERATIONS.md). |
| **Vintage Bag Edit** | Pinterest-led daily handbag carousels, a separate browser-local likes shelf, researched designer buy bands, active RSS/API listing cross-references, and observed asking-price history. See [Bag Intelligence](docs/BAG-INTELLIGENCE.md). |

The dashboard's counts come from the loaded data files; they are not fixed promises about how many new listings a provider will return. The marketplace radar's 4,494 links are live search shortcuts across twelve resale destinations, not scraped inventory.

## Main workflows

### Marketplace search directory

The collection workspace provides 529 curated vintage/resale search phrases and 4,494 live links across **eBay, Mercari, Depop, Poshmark, Grailed, Etsy, The RealReal, ShopGoodwill, GoodwillFinds, OfferUp, Facebook Marketplace, and Craigslist DC/MD**. The directory can be filtered by term/platform, expanded from its first 48 results, and used with a custom search box that opens the same query across all twelve destinations. These links are manual destinations, not collected product cards. Automated Depop collection remains disabled pending verifiable permission. eBay uses the official Browse API only and requires approved credentials. Etsy uses the official Open API v3 only; cross-shop public listing discovery requires Etsy Commercial Access and the `ETSY_API_KEY` repository secret.

### Collection and publishing

- `.github/workflows/collect.yml` runs on its schedule and can be started manually from **Actions → collect → Run workflow**.
- Collection is staged: valid marketplace listings are saved before slower image matching and public/historical research.
- A failed or blocked source must not erase its previous good records. Empty marketplace output is not allowed to replace a non-empty saved inventory.
- The workflow runs the test suite before deployment, publishes the static site through GitHub Pages, and persists non-empty listing checkpoints to the repository.
- `.github/workflows/match-pinterest.yml` resumes the image-matching queue on its schedule and supports a manual run.
- GitHub Actions checks are the deployment gate. A green unit-test run verifies the tested offline behavior; it does not guarantee that an external provider, token, or live feed is available.

### Pinterest references

The intended reference set is the five original Pinterest boards (Outfits, Twinkle Toes, Bags Baby, On Top, and Bottom Bitches) plus the local WrightCountryQue reference folder. The API importer is allowlisted to the five named boards only. WrightCountryQue is indexed from its dedicated local folder and nested gallery-dl paths.

The local scanner accepts direct images under the six approved top-level folders and nested gallery-dl paths under `Pins/` or `pins/`. Nested paths are checked against the expected account for the board. It ignores unrelated folders and accounts, skips non-image files, de-duplicates repeated images, and excludes the globally blocked Baby Me section/path. The Outfits board keeps its four named child sections (On Top, Bottom Bitches, Bags Baby, and Twinkle Toes) as section labels rather than inventing separate parent boards.

The Windows helper `sync_pins.ps1` downloads the five named boards and the WrightCountryQue account using gallery-dl. It uses a request delay and bounded retries; it is not a login or anti-bot bypass. Install gallery-dl locally before using the script. The default executable path is the known Anaconda installation on the original Windows machine; update `$GalleryDl` in the script if the executable is installed elsewhere.

The scheduled collector builds `data/pinterest_manifest.json` from committed `Pins/` images and the single scoped public Outfits RSS feed. The collector cannot read files that exist only on a personal computer. To make a local reference folder available to the public GitHub Actions build, its files must be committed to this public repository. Those files then become public. Do not upload private images or folders.

The read-only Pinterest API importer reads only the five explicitly allowlisted board names visible to the configured OAuth token. The API token must belong to the account that owns those five boards; the importer does not discover unrelated accounts. WrightCountryQue is handled through the dedicated local folder/profile download rather than importing every board returned by the API token. Pinterest credentials are optional. An app/client key by itself is not an OAuth access token.

Only the full image-to-image lane creates qualified `pinMatches`. Preliminary archetype/style suggestions are shown separately and must not be counted as confirmed visual matches. Similarity is a discovery signal, not proof of brand, authenticity, or exact product identity.

### Dropbox-hosted Pinterest photo library

The optional Dropbox photo library connects through the existing free Cloudflare Worker using a Dropbox App folder, so the integration cannot access the rest of the account. It stores the six approved reference boards under `/Attic Radar/Pinterest Photos/` inside that app folder, provides a private browser-based folder importer, and serves approved images back into the Pinterest refs gallery. The import tool is available at [Dropbox Photo Library](dropbox-import.html); setup and OAuth permissions are documented in [DROPBOX_SETUP.md](DROPBOX_SETUP.md).

The integration uses the existing `ATTIC_KV` namespace for OAuth state and the private Dropbox refresh token. Dropbox app secrets and the import token must be configured as Cloudflare Worker secrets. The browser never receives Dropbox credentials. The importer copies images from the local `Pins` directory and never deletes originals. Only Outfits, Twinkle Toes, Bags Baby, On Top, Bottom Bitches, and WrightCountryQue are accepted. R2 remains disabled.

### Shared saved finds

Saved Finds uses the free Cloudflare Worker `attic-radar-api` and its `ATTIC_KV` namespace. A visitor clicks a heart once; the browser calls the Worker and the shared list is available to everyone. Visitors do not need GitHub accounts, do not see an issue form, and are not asked to sign in. The existing Firebase shared-favorites document is read once by the browser adapter when the KV list is first initialized, then new saves use Cloudflare. Firebase is not used for ongoing writes. Browser-only manual listings remain local to that browser and cannot be saved to the public shared list.

The Worker endpoints, KV binding, Cron Trigger, deployment steps, and smoke tests are documented in [CLOUDFLARE_DEPLOY.md](CLOUDFLARE_DEPLOY.md). KV is eventually consistent; simultaneous writes to the same key are not transactional.

### Local sale map

Open **Local sale map** from the dashboard or visit `map.html` directly. The map is centered on Frederick, Maryland and starts at a 75-mile radius. The radius selector supports 10, 25, 50, 75, and 100 miles. **Today** shows today through the next 30 days; **Last 5 years** restores the historical date range.

The map combines published sale snapshots and keeps event sources separate from manual search links. It can also show an optional aggregate Census/ACS context layer and public parcel boundaries. A map pin is shown only when the source provides a sufficiently specific public location or an explicitly named neighborhood. A street address withheld by an advertiser must remain null and unpinned until it is released. City- or ZIP-only records are not assigned guessed coordinates.

The Census/ACS context is aggregate neighborhood/block-group data. It is not an appraisal and is never used to profile an individual household or predict that a resident will move or sell. Historical newspaper discovery records are leads unless the original notice supplies an explicit sale date; publication dates and archive-capture dates are not sale dates. See [docs/SALE-DISCOVERY.md](docs/SALE-DISCOVERY.md) and [docs/FREE_COLLECTION_POLICY.md](docs/FREE_COLLECTION_POLICY.md).

## Free and permitted collection policy

The project is intended to cost $0 to run. Do not add paid APIs, scraping-credit services, paid proxies, paid search endpoints, or subscription automation. Follow each site's public API/feed terms and robots rules. Stop when a site blocks access or requires authorization; do not bypass challenges, authentication, or rate limits. A free service can still impose fair-use limits and can be unavailable.

Current capability boundaries:

- **Public RSS/Atom feeds:** configured in `sources.json`; each source reports its own status.
- **eBay:** official Browse API only. Production access is approval-based. Without approved credentials, eBay is reported as not configured or blocked; rendered search pages are not scraped.
- **Pinterest:** optional read-only API token and scoped public/local reference sources.
- **Depop:** do not treat direct search links or manual URLs as permission for automated crawling. Automated access remains subject to documented authorization and provider limits.
- **Etsy:** the official Open API v3 is the only automated collection path. Cross-shop public listing discovery requires Etsy Commercial Access and the `ETSY_API_KEY` repository secret (`keystring:shared_secret`). Without both, automated collection cannot run. No Etsy page scraping or access-control bypass is used.
- **Estate-sale directories and classifieds:** direct search links are available where an automated feed/API is not authorized or reliable. A link is not counted as a collected sale event.

A source being listed in the dashboard does not mean it returned listings in the latest run. Check the source status, last checked time, and message.

## Setup

1. In the repository, open **Settings → Pages** and set **Build and deployment → Source** to **GitHub Actions**.
2. The Cloudflare Worker is deployed at `https://attic-radar-api.attic-radar-feedback.workers.dev`; its `ATTIC_KV` namespace is already created and bound. Do not create a duplicate namespace.
3. Keep the repository public if using the public GitHub Pages site.
4. Open **Actions** to inspect the latest `tests`, `feature-tests`, `collect`, and `match-pinterest` runs.
5. Add optional credentials only as repository Actions secrets. Never commit a key or paste it into a public file or log.

Optional secrets:

| Secret | Purpose |
|---|---|
| `PINTEREST_ACCESS_TOKEN` | Read-only OAuth access for the five allowlisted boards on the account that owns them. |
| `PINTEREST_API_KEY_TOKEN` / `PINTREST_API_KEY_TOKEN` | Accepted legacy names for the Pinterest access token. |
| `EBAY_CLIENT_ID`, `EBAY_CLIENT_SECRET` | Official Browse API application credentials; production approval may be required. |
| `ETSY_API_KEY` | Etsy Open API v3 keystring and shared secret, formatted `keystring:shared_secret`; cross-shop discovery requires Commercial Access. |
| `GEOAPIFY_API_KEY` | Optional fallback when the U.S. Census geocoder cannot resolve a full public street address. |
| `CENSUS_API_KEY` | Optional Census API credential; public data is also available without it. |

Optional workflow variables:

- `PIN_MATCH_BATCH_LIMIT`: listing photos per image-matching batch; default 240, clamped to 1–1000.
- `COLLECT_STAGE`: internal staged collector selector (`all`, `marketplace`, `match`, or `research`).

## Local development and tests

Python 3.12 is used by the workflows. Install `requirements.txt` and the Playwright browser used by the browser smoke tests, then run:

```powershell
python -m pip install -r requirements.txt
python -m pip install playwright
python -m playwright install chromium
python -m unittest discover -s tests -v
python -m compileall -q archetype_matcher.py collector.py depop.py connectors.py marketplace_collectors.py matching.py location pinterest resale_live_app tests
```

For the static site, run `npm install` and `npm run dev` if you want the optional local Node preview. GitHub Pages does not require Node to serve the published static HTML.

The browser tests use deterministic local fixtures. They exercise navigation, filters, sorting, show-more, listing details, board controls, marketplace search, manual import/export/removal, and the Git-backed favorites request flow. They do not submit real GitHub issues or prove third-party credentials are valid.

## Important implementation limits

- The site is static. Shared saves and notification read state are written through the Cloudflare Worker; the static site itself does not contain Cloudflare credentials.
- Search-area settings saved in the browser are local preferences/export data; they do not silently rewrite `sources.json` or change scheduled collector queries.
- A local image folder that has not been committed to the repository is not available to GitHub Actions or the public Pages deployment.
- Automatic collection is limited to currently configured and permitted sources. The map's direct directory links are manual destinations, not crawled event feeds.
- Provider access, image availability, listing freshness, and sale details must be checked at the original seller/source.
