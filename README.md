# Attic Radar

Live address: `rightpinkgirl1010.github.io/vint-discovery-engine/` (over HTTPS; `REPO` is your repository name).

## Folder structure

```
vint-discovery-engine/
  index.html                  the website (its CSS and JavaScript are inside it)
  collector.py                collects permitted feeds and optional official eBay API listings
  requirements.txt            Python packages (torch is installed by the workflow)
  README.md
  data/
    listings.json             collected public listings
    favorites.json            one public shared saved-finds list
  .github/workflows/
    collect.yml               schedule, collector and Pages deployment
    update-favorites.yml      commits save/remove requests to favorites.json
  scripts/
    process_favorite_requests.py validates and commits shared save requests
  worker/
    ebay-deletion.js          optional eBay account-deletion endpoint
  pins/                       optional: your own pin images (.jpg .png .webp)
```

## Before you start

1. The website and published listing data are public because the project uses free GitHub Pages.
2. eBay rendered search-page collection is disabled after an HTTP 403 response. The collector does not retry or bypass the block. eBay's official Browse API production access is restricted to approved partners; developer credentials alone do not guarantee production access.
3. If a marketplace refuses a request or presents an access challenge, the collector stops that source and retains its previous successful listings. eBay uses only its official Browse API; its blocked rendered search page is never scraped or retried.

## Saved finds

Attic Radar stores one public shared saved-finds list in `data/favorites.json` in this GitHub repository. No Cloudflare account, external database, paid service, or browser write token is required.

When a visitor clicks a heart, the website opens a pre-filled GitHub issue. The visitor signs in to GitHub if needed and selects **Create issue**. The `update-git-backed-favorites` Action validates the listing ID, commits the save or removal to the JSON file, dispatches a Pages redeployment, and closes the request issue. All visitors see the same list after the site republishes.

**GitHub account required for saving:** GitHub Pages is static and cannot securely write to its own repository for anonymous visitors. The heart button therefore opens the confirmation step on GitHub. Browser-only manual listings remain local and cannot be shared unless they are added to the public inventory.

See `docs/shared-favorites-setup.md` for the request flow and limitations.

## Setup

### 1. GitHub

- Use the existing public `vint-discovery-engine` repository.
- In **Settings > Pages**, set **Source** to **GitHub Actions**. Do this before adding files.
- The project files are added through the existing local Git clone, keeping the folders.
- Your computer may hide `.github`. If it does not upload, use **Add file > Create new file**, type `.github/workflows/collect.yml` as the name, and paste the contents.
- Use `main` as the branch name.

### 2. Run the marketplace collector

- Open **Actions > collect > Run workflow**.
- Open the latest run and inspect **Collect marketplace listings and publish first checkpoint**.
- eBay collection uses the official Browse API only. Without credentials, its status is `not_configured`; no rendered search-page scraping is attempted.
- A source status of `blocked` or `unavailable` means that source did not refresh. Its previous listings are retained as unverified rather than being replaced with an empty result.

### Optional eBay API setup

- Create an application in the eBay Developer Program.
- Request production access for the Buy Browse API. Production access is approval-based; developer keys alone may not be sufficient.
- In the repository, open **Settings > Secrets and variables > Actions > New repository secret**.
- Add `EBAY_CLIENT_ID` and `EBAY_CLIENT_SECRET` as separate secrets. Never commit these values or paste them into chat.
- The next collection run will use the official API. If the credentials are missing, expired, or denied, the collector reports `not_configured`, `unavailable`, or `blocked` and preserves old rows as unverified. It does not retry access challenges or fall back to scraping.

### Environment variables and bindings reference

- `EBAY_CLIENT_ID`, `EBAY_CLIENT_SECRET` (`ebay_api.py`, GitHub Actions): OAuth `client_credentials` credentials for the official eBay Browse API.
- `PIN_MATCH_BATCH_LIMIT` (`collector.py`): Optional integer controlling how many listing photos are processed per Pinterest image-matching batch run (defaults to `240`, clamped `1`–`1000`).
- `COLLECT_STAGE` (`collector.py`): Optional pipeline stage selector (defaults to `all`, case-insensitive). Supported values: `all`, `marketplace`, `match`, `research`.
- `VERIFICATION_TOKEN` (`worker/ebay-deletion.js`, optional Cloudflare Worker): Secret concatenated with `challenge_code` and `ENDPOINT_URL` for SHA-256 GET challenge verification.
- `ENDPOINT_URL` (`worker/ebay-deletion.js`, optional Cloudflare Worker): Public URL of the eBay Marketplace Account Deletion Worker endpoint used in SHA-256 GET challenge verification.
- `EBAY_ID`, `EBAY_SECRET` (`worker/ebay-deletion.js`, optional Cloudflare Worker): eBay app credentials used by the Worker to request an OAuth token and fetch notification public keys for ECDSA signature verification (separate from `EBAY_CLIENT_ID` / `EBAY_CLIENT_SECRET`).

### Committing listings to the repository (optional, off)

To turn it on: **Settings > Secrets and variables > Actions > Variables**, add `COMMIT_LISTINGS` with the value `true`. It is off because Git history keeps every old listing, including ended ones, which conflicts with the deletion rule. The website does not need it. If the commit step is refused, set **Settings > Actions > General > Workflow permissions** to **Read and write**.

## Schedule

GitHub turns off scheduled workflows in a public repository after 60 days without repository activity. If GitHub emails you about it, open **Actions > collect** and choose **Enable workflow**.

## Pinterest outfit references

Add a Pinterest OAuth access token with board-read permission as a GitHub Actions repository secret. The preferred name is `PINTEREST_ACCESS_TOKEN`; `PINTREST_API_KEY_TOKEN` and `PINTEREST_API_KEY_TOKEN` are also accepted. The read-only importer (`pinterest/api.py`) reads 5 target boards (`outfits`, `twinkle toes`, `bags baby`, `on top`, and `bottom bitches`), globally excludes the `Baby Me` (`baby me`) section, and caps imports at 3,000 pins (`max_pins_per_board=3000`, `max_total_pins=3000`). Unrelated boards on the account are not used. An app/client key alone is not an access token.

The marketplace checkpoint is deployed before visual matching begins. A fast preliminary lane uses CLIP image embeddings to cluster the actual Pinterest reference photos into up to three visual archetypes per section. It aggregates the member pins' garment types, colors, materials, silhouettes and aesthetic evidence into readable labels, then compares listing photos against the visual cluster centroids. The dashboard reports this preliminary queue separately. These are discovery suggestions only: they do not write qualified `pinMatches`, raise visual-match scores, or count toward the 200-match target. The separate slower image-to-image lane compares listing photos with the full reference-photo set; only that lane can qualify a Pinterest match. Its qualified-match checkpoint is deployed before the slower historical/public research enrichment stage, so confirmed finds reach the dashboard sooner.

Every listing photo with a usable source image is queued for CLIP comparison against the same stable, sorted Pinterest reference set. The matcher handles up to 240 new listing photos per batch by default (configurable via `PIN_MATCH_BATCH_LIMIT`, clamped `1`–`1000`), records a per-photo fingerprint, and resumes from the next unfinished listing on the next run. A dedicated matching workflow runs hourly between marketplace collection runs and can also be started manually. The overview page shows completed and remaining photos and links to **Run Pinterest matching** in GitHub Actions. The link opens the workflow page; choose **Run workflow** to start a batch immediately. The scheduled queue also resumes hourly without a manual click. Search-page collection does not perform reverse-image searches against eBay. GitHub-uploaded reference images in `pins/` or `Pins/` and the RSS feed remain supplemental sources; exact duplicate image fingerprints are deduplicated.

The collector keeps the top five Pinterest similarities even when a score is below 10%; those low scores remain visible as weak similarities and contribute very little to deal ranking. Similarity is not proof of authenticity or an exact product match. Reused seller/reference photos are flagged for verification.

## Notion

Type `/embed` in Notion and paste your site address. Shared saved finds are stored in the repository's `data/favorites.json` file. Ratings and manual entries remain browser-local, and may be separate in an embedded view.

## Listing transparency and bulk lots

Every collected feed, marketplace result, and manual URL import passes through the same bundle-transparency filter. Opaque mystery boxes, blind bundles, random assortments, and undocumented grab bags are excluded. A lot or grab bag is retained when its contents are actually documented (for example, a stated quantity and item type, or an itemized list of the included categories). A generic "bundle" label alone is not enough.

The source list includes public Shopify Atom feeds such as Vintage Vixen and F AS IN FRANK. These are ordinary public product feeds; they do not require paid scraping services. Mystery-box products on those stores are filtered by the same rule before they enter the inventory.

## Changing things

- Marketplace query terms and per-run limits: the platform sections in `sources.json`; search shortcuts: `SEARCHES` in `index.html`.
- Brands: the Sources tab (this browser), or `BRANDS` in `index.html`.
- Board feeds: `FEEDS` in `collector.py`.
- New search sites: `SITES` in `index.html`.

## Multi-marketplace update

This section replaces the older notes above where they differ.

- eBay page collection is disabled after HTTP 403. The collector does not retry or bypass the block. eBay Browse API production access is restricted to approved partners; credentials alone are not enough. The old account-deletion Worker is not called by the collector.
- Feeds: add RSS or Atom feeds to `sources.json`. Only add a feed whose site lets you read it automatically. The collector follows each site's `robots.txt`. Six additional alternative/vintage feeds are configured and have each returned 25 listings in a live collection: Goth With Glitter Preloved, Bad Moon Vintage, Ragstock, Thrifted, The Vintage Twin and Good Style Shop Vintage. Google Alerts can be used as a free manual discovery aid; email alerts are not automatically ingested unless Google exposes a public RSS feed URL.
- **Zero-cost policy:** no Scavio, Apify, SearchAPI.io, paid scraping credits, paid proxies, or subscription search services. The standalone Resale Live Finder uses manual marketplace search links; automated paid providers are hard-disabled.
- **Historical sales:** the collector checks the Internet Archive Wayback Machine and Common Crawl for public Frederick-area listing pages. Only records with an explicit sale date are added as dated historical events. Archive capture dates are kept separately and are never mistaken for sale dates. See `docs/FREE_COLLECTION_POLICY.md`.
- **Map dates:** the map defaults to a five-year range. Today narrows it to today through the next 30 days; Last 5 years restores the broad range. Upcoming pins are blue, ongoing pins green, and completed pins gray. Completed pins disappear when the selected range no longer includes their sale dates.
- **History:** feed listings are carried between runs in the GitHub Actions cache (up to 500 per feed). GitHub can clear that cache, so it is not a permanent archive.
- **If a feed fails:** its earlier listings stay, the site still deploys, and the run shows red. Details are under **Sources** on the site.
- **Pin photos:** the `Pins` folder is read with any capitalisation.
- **Tests:** `python -m unittest discover -s tests`

## Free public-data integrations

The scheduled collector also refreshes `data/public_sources.json` without API keys or paid services:

- **Frederick County GIS:** the map has an optional parcel-boundary overlay. The collector requests only numeric assessment fields and publishes aggregate value summaries; it does not publish parcel addresses, owner names, IDs or individual records.
- **Maryland Open Data:** the collector discovers the public parcel/property layer and computes an aggregate local assessment summary when a supported value field is available. This is a separate cross-check, not an individual appraisal.
- **Library of Congress:** searches Chronicling America for Frederick-area sale/classified newspaper references. These appear as archive discoveries with source links. A newspaper's publication date is never treated as the date of a sale.
- **Common Crawl:** remains part of the existing historical archive collector alongside the Internet Archive. Only explicit dates on the archived page can create historical sale events; crawl timestamps are provenance only.
- **National Weather Service:** publishes the current Frederick-area forecast as optional event-planning context. It is not historical weather and is not used to change property values or sale rankings.

The map's **Public-data context** section displays parcel summaries, NWS forecast periods and Library of Congress results. The **Parcel boundaries** control requests up to 1,000 outlines for the current Frederick-area map extent directly from the county GIS service. If that service is unavailable, the existing sale map and Census property-context layer continue to work.

All integrations are best-effort and isolated. A provider outage must not stop the site from publishing. The collector requires no eBay API credentials. Pinterest and optional public-data integrations may still use their separately configured tokens or keys. Free public services still have usage limits and terms; automated access is limited to the configured and authorized collection methods.

## Attic Radar marketplace search directory

The public website's marketplace radar contains 305 curated vintage/resale search terms, linked across **eBay, Mercari, and Depop** (915 live search shortcuts). The directory appears at the top of the website's **Marketplace radar** workspace. It includes vintage streetwear labels, bags, shoes, clothing, bundles, and estate-sale wording. Visitors can filter the saved terms, see the first 48 results by default, expand to the full directory, or enter a new query to open it on all three marketplaces at once.

These links open the marketplaces' live search pages. They are not represented as scraped product cards and do not imply that a listing was imported into Attic Radar.

- The visible search directory and its term/link data live in `index.html` and `data/featured.json`.
- **Depop:** its Help Centre says the API is not currently open to the public, and its API terms restrict automated scraping unless expressly authorised in writing. Attic Radar uses live search links and keeps automated collection off unless written permission is granted. See [Depop API access guidance](https://depophelp.zendesk.com/hc/en-gb/articles/4411154329233-Selling-as-a-charity-or-business) and [API terms](https://partnerapi.depop.com/api-docs/terms/).
- **Mercari:** its Prohibited Conduct policy bars robots, spiders, crawlers, scrapers, and other automated means not provided by Mercari from accessing the service or extracting data. Attic Radar uses live search links and keeps automated collection off. See [Mercari Prohibited Conduct](https://www.mercari.com/us/help_center/topics/account/policies/prohibited-conduct/).
- eBay collection remains limited to the official Browse API and requires production access plus repository credentials.
- Marketplace challenges, blocks, and rate limits are respected. No login automation, access-control bypass, paid scraping provider, or required paid API is used.
