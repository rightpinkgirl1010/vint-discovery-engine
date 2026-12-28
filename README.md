# Attic Radar

Live address: `https://rightpinkgirl1010.github.io/vint-discovery-engine/` (REPO is your repository name).

## Folder structure

```
vint-discovery-engine/
index.html                  the website (its CSS and JavaScript are inside it)
collector.py                searches eBay and writes data/listings.json
requirements.txt            Python packages (torch is installed by the workflow)
 README.md
 data/
istings.json           starts empty
.github/workflows/
 collect.yml             schedule, collector and Pages deployment
 worker/
 ebay-deletion.js        goes to Cloudflare, not to the website
pins/                       optional: your own pin images (.jpg .png .webp)
```

## Before you start: three limits

1. **eBay may refuse live searches.** eBay says live use of its Buy APIs (which include the Browse search this uses) is for approved partners, applied for through the eBay Partner Network, and approval is not guaranteed: https://developer.ebay.com/api-docs/buy/static/buy-requirements.html. Photo search may be refused too. The run log shows exactly what eBay answered.
2. **The repository must be public** for free GitHub Pages. The website, your pin images and the listing data are visible to anyone with the address.
3. **Default:** eBay is optional and uses its official developer API; public RSS/Atom feeds and free archive indexes are also collected. Paid scraping and metered search providers are disabled and must not be reintroduced. The sale map includes address/neighborhood precision and a five-year date filter.

## Setup

### 1. GitHub
1. Use the existing public vint-discovery-engine repository.
2. In **Settings > Pages**, set **Source** to **GitHub Actions**. Do this before adding files.
3. The project files are added through the existing local Git clone, keeping the folders.
4. Your computer may hide `.github`. If it does not upload, use **Add file > Create new file**, type `.github/workflows/collect.yml` as the name, and paste the contents.
5. Use `main` as the branch name.

Without eBay keys, eBay is simply marked off; this is normal and does not require a paid plan. Archive providers may return no historical pages, which is also nonfatal.

### 2. eBay developer account and account deletion notices
1. Register at https://developer.ebay.com and create a **Production** keyset. eBay keeps it disabled until step 8 below is done.
2. Sign up free at Cloudflare. Under **Workers & Pages**, create a Worker from the Hello World template and deploy it.
3. Choose **Edit code**, replace everything with `worker/ebay-deletion.js`, and deploy.
4. Copy the Worker's address, for example `https://name.yourname.workers.dev`.
5. Make up a verification token: 32 to 80 characters, only letters, numbers, `_` and `-`.
6. In the Worker's **Settings > Variables and Secrets**, add these as secrets:
   - `VERIFICATION_TOKEN`: your token
   - `ENDPOINT_URL`: the Worker address, typed exactly as you will give it to eBay
   - `EBAY_ID`: the App ID (Client ID)
   - `EBAY_SECRET`: the Cert ID (Client Secret)
7. In the eBay developer portal, open **Alerts & Notifications** for the Production keyset and choose **Marketplace Account Deletion**.
8. Enter your email, the Worker address and the token, then save.
9. Use **Send Test Notification** and confirm it succeeds.

**Why not the exemption?** It is only for apps that do not persist eBay data. This app saves listing data (item ID, title, price, shipping, photo link, item link, condition, date, offer and pickup flags, match score) in a published file. It saves no seller or buyer names or IDs, so there is nothing to erase when a notice arrives, but it does persist eBay data. Rules: https://developer.ebay.com/marketplace-account-deletion

If you later add seller names or other user data, the Worker must also delete that user's data.

### 3. Add the keys to GitHub and run
1. **Settings > Secrets and variables > Actions > New repository secret**: add `EBAY_ID` and `EBAY_SECRET`.
2. **Actions > collect > Run workflow**.
3. Open the run, then the **collect** step. It ends with `N listings found this run`.

## eBay license points to read before relying on this
Source: https://developer.ebay.com/join/api-license-agreement

| Rule | What the app does |
|---|---|
| Shown listing data no older than 6 hours, or say how old it is | Runs about every 5 hours and shows the data's age. GitHub can start scheduled runs late. |
| Delete content that is no longer publicly available | Publishes only the latest run. |
| Do not mix eBay content with other content in a public display | eBay results and your own finds are in separate groups. **Open question:** your pin still sits beside the eBay photo. |
| Do not use eBay content to suggest or model prices for eBay items | **Open question:** the "Price vs sold" score and "Underpriced" filter compare eBay asking prices with a figure you type. Leave that box empty on eBay items if you want to avoid this. |
| Restrictions on AI use (added June 2025) | **Not checked:** the text of these could not be retrieved. Read it, because photo matching runs an AI model on eBay photos (it does not train on them). |

## Committing listings to the repository (optional, off)
To turn it on: **Settings > Secrets and variables > Actions > Variables**, add `COMMIT_LISTINGS` with the value `true`.
It is off because Git history keeps every old listing, including ended ones, which conflicts with the deletion rule. The website does not need it. If the commit step is refused, set **Settings > Actions > General > Workflow permissions** to **Read and write**.

## Schedule
GitHub turns off scheduled workflows in a public repository after 60 days without repository activity. If GitHub emails you about it, open **Actions > collect** and choose **Enable workflow**.

## Pinterest
The collector tries your board's RSS feed (`outfits.rss`). It may be empty, blocked or miss your subboards, and Pinterest does not promise it. The log prints `N pins loaded`. For reliable matching, save images into `pins/` (subfolders such as `pins/bags-baby/` work). These files become public.

Match percentages come from an image model and the cut-offs are rough. Treat "Possible exact match" as something to verify.

## Notion
Type `/embed` in Notion and paste your site address. Ratings, saves and manual finds are stored in the browser, and the embedded view may keep them separately from the direct site. Use **Sources > Download backup** to move them.

## Changing things
- Searches: `QUERIES` and `LOCAL` in `collector.py`; search links: `SEARCHES` in `index.html`.
- Brands: the **Sources** tab (this browser), or `BRANDS` in `index.html`.
- Board feeds: `FEEDS` in `collector.py`.
- New search sites: `SITES` in `index.html`.


## Multi-marketplace update

This section replaces the older notes above where they differ.

- **eBay keys are optional.** Without them the run succeeds, eBay shows as `off`, and the eBay search links still work. The account deletion Worker is unchanged.
- **Feeds:** add RSS or Atom feeds to `sources.json`. Only add a feed whose site lets you read it automatically. The collector also follows each site's robots.txt. Google Alerts can be used as a free manual discovery aid; email alerts are not automatically ingested unless Google exposes a public RSS feed URL.

```json
{
  "feeds": [
    { "name": "Shop name", "url": "https://the-shop.example/feed", "include": ["purse", "bag", "boots"] }
  ]
}
```

(That address is a placeholder.) `include` is optional and keeps only items mentioning one of those words. `"enabled": false` pauses a feed and keeps its listings. Removing a feed removes its listings at the next run.

- **Zero-cost policy:** no Scavio, Apify, SearchAPI.io, paid scraping credits, paid proxies, or subscription search services. The collector has no secrets or code paths for those services. The standalone Resale Live Finder uses manual marketplace search links; automated paid providers are hard-disabled.
- **Historical sales:** the collector checks the Internet Archive Wayback Machine and Common Crawl for public Frederick-area listing pages. Only records with an explicit sale date are added as dated historical events. Archive capture dates are kept separately and are never mistaken for sale dates. See [docs/FREE_COLLECTION_POLICY.md](docs/FREE_COLLECTION_POLICY.md).
- **Map dates:** the map defaults to a five-year range. **Today** narrows it to today through the next 30 days; **Last 5 years** restores the broad range. Upcoming pins are blue, ongoing pins green, and completed pins gray. Completed pins disappear when the selected range no longer includes their sale dates.
- **History:** feed listings are carried between runs in the GitHub Actions cache (up to 500 per feed). GitHub can clear that cache, so it is not a permanent archive.
- **If a feed fails:** its earlier listings stay, the site still deploys, and the run shows red. Details are under **Sources** on the site.
- **Pin photos:** the `Pins` folder is read with any capitalisation.
- **Tests:** `python -m unittest discover -s tests`

## Optional resale marketplace collection

Marketplace results are merged into the existing `data/listings.json` and appear in the existing **Finds** tab under **From resale marketplaces**. This is periodic collection from GitHub Actions, not real-time streaming. The separate Flask app in `resale_live_app/` is not deployed as another website.

Collection is **off by default**. No paid provider is called unless its matching Actions variable is enabled.

1. Open **Settings > Secrets and variables > Actions > Secrets**.
2. Add `APIFY_TOKEN` as a repository secret. Never put it in a file, HTML, JavaScript, or chat.
3. For Facebook only, add `SEARCHAPI_KEY` as a separate repository secret.
4. Under **Settings > Secrets and variables > Actions > Variables**, add:
   - `ENABLE_APIFY_COLLECTION` = `true` to enable Poshmark, Mercari, Depop and Vinted through Apify.
   - `ENABLE_FACEBOOK_COLLECTION` = `true` to enable Facebook Marketplace through SearchAPI.io.
   - `FACEBOOK_LOCATION` = `frederick` (optional; provider-specific location text).
   - `RESALE_QUERY_LIMIT` = `10` (optional; maximum 1–10 searches per enabled provider per collection run; default 10).
   - `RESALE_QUERIES` (optional; separate searches with `|`). If unset, the collector runs ten targeted searches covering FUBU/Phat Farm/Akademiks/Rocawear, Wu Wear, 90s/Y2K graphic tees and denim, Coach/Dooney/Brighton/Etienne Aigner bags, size 10 boots, size 11–12 shoes, and clothing bundles.
5. Open **Actions > collect** and run the workflow manually. Check the **collect** step and the website's **Sources** tab.

**Cost warning:** Each Apify query starts an actor run. With the default ten queries, enabling Apify can start ten actor runs every scheduled collection (about every five hours). Facebook similarly makes one SearchAPI request per query. Check current provider pricing, actor compute/proxy charges, and account limits before enabling either variable. Keep the variables unset or set to `false` to leave collection disabled. The code never calls providers during tests.

The collector keeps the previous results for a marketplace when its provider errors or returns no usable listings. When a provider returns new usable listings, those replace that marketplace's prior collected set. Results are deduplicated and retain the original listing URL. Automated access can be blocked or restricted; the collector does not bypass logins, CAPTCHAs, robots rules, or platform access controls.


### Independent neighborhood property context

The map can shade Census block-group polygons even when no sale is currently listed. The free 2024 ACS/TIGERweb layer includes the most common owner-occupied home-value band, the most common housing construction period, and owner-occupied share. Select a metric and switch **Property context** on in the map toolbar. This is neighborhood-level housing-stock context, not an appraisal or a prediction of what a home contains.

Dated, geocoded sale updates are counted separately by block group and selected date range. The observed-sale metric can show where listings have appeared over time, but does not alter ACS property-value estimates.
