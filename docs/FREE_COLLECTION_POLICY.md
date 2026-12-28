# Attic Radar: $0 collection policy and historical archives

## Hard $0 policy

The project must not call paid APIs, paid scraping-credit services, paid proxy pools, metered search endpoints, or subscription-only data providers. Scavio, Apify and SearchAPI.io collection have been removed from the active collection path. The standalone Resale Live Finder now reports automated scraping as disabled and retains manual marketplace links.

Before adding a source, confirm that:
1. Its public endpoint is usable without payment or a paid/trial credit balance.
2. The source permits the proposed automated access and the collector follows its robots.txt / published terms.
3. It does not require a paid proxy, actor, API key purchase, or metered request.
4. Failures are isolated so one source cannot erase prior data or stop the site from publishing.

Free services can still impose fair-use limits, availability constraints, and acceptable-use rules. $0 means no paid service is intentionally invoked; it does not mean unlimited requests or guaranteed uptime.

## Current free collection

- Public RSS/Atom feeds configured in `sources.json`.
- Optional eBay Buy Browse API access using free developer credentials.
- Optional read-only Pinterest API access using an approved token.
- U.S. Census geocoder for public full street addresses.
- OpenStreetMap Nominatim for named-neighborhood centroids, with caching and conservative request pacing.
- Internet Archive Wayback Machine CDX and Common Crawl indexes for historical sale-page recovery.
- Manual search links for local estate, yard-sale, newspaper-classified, and marketplace websites.

No paid provider secret is read by the scheduled collector. GitHub Actions uses standard hosted runners and GitHub Pages; keep the repository public and do not switch to paid runners or paid add-ons.

## Five-year historical map

The archive collector checks known Frederick-area listing paths in Wayback and yearly Common Crawl indexes. It extracts a map event only when the archived page itself contains an explicit, parseable sale date. The archive capture timestamp is stored separately as provenance and is never substituted for the sale date.

Recovered records are marked historical, retain the original source URL and (for Wayback captures) an archive replay URL, and are cached in `data/historical_sales.json`. The collector merges this cache into `data/listings.json` sale records so old discoveries persist between runs.

Coverage is necessarily incomplete: an archive can only recover pages it captured, and a search-results page may not expose all listing details. Historical records without a reliable date or a sufficiently precise location remain unpinned. Never infer a street address or sale date from an archive capture date.

## Google Alerts (free, manual discovery)

Create alerts at https://www.google.com/alerts using searches such as:

- `("estate sale" OR "yard sale" OR "garage sale") Frederick MD`
- `("moving sale" OR "tag sale" OR auction) Frederick County Maryland`
- `site:fredericknewspost.com ("estate sale" OR "yard sale" OR auction)`
- `site:classifieds.gannettclassifieds.com Frederick ("estate sale" OR auction)`

Choose a reasonable frequency (for example, once a day) and review results manually. Google Alerts is an email/alert discovery source, not a public bulk listings API. It is not automatically ingested into Attic Radar unless a public RSS feed URL is explicitly available and added to `sources.json`; do not add private email credentials or build a paid email-ingestion dependency.

## Map behavior

- The date filter can reach back five years.
- **Today** shows today through the next 30 days (active and upcoming opportunities).
- **Last 5 years** restores the broad historical window.
- Upcoming pins are blue, ongoing pins green, and completed pins muted gray.
- Completed pins only appear when the selected date range overlaps the sale dates. They disappear from the Today view after their end date.
- Exact public street addresses and explicitly named neighborhoods are mapped at their appropriate precision. City-only records are not assigned guessed pins.


## Independent property context layer

The map's property-context overlay is refreshed independently of sale collection. It uses the U.S. Census Bureau's 2024 ACS 5-year block-group estimates and 2024 generalized TIGERweb block-group boundaries, both public and free. It reports the most common owner-occupied home-value band, the most common housing construction period, and owner-occupied share. These are aggregate housing-stock descriptors, not appraisals, asking prices, sale prices, or indicators of what is inside a home.

Dated sale events with a reliable block-group GEOID are counted separately in the selected date range. Those observations can show where sale listings have actually appeared, but they do not alter the ACS home-value ranges: sale listings are a biased and incomplete sample and are not a valid substitute for property valuation data. The overlay is not dependent on any sale existing.


## Additional free public datasets

- **Frederick County GIS:** optional browser-side parcel boundary outlines from the county's public ArcGIS parcel layer. The map requests at most 1,000 shapes for its local extent and requests only object IDs with geometry. No parcel records are copied into the public listing feed.
- **Frederick County and Maryland parcel assessment context:** the scheduled collector queries numeric value fields only, then publishes local aggregate count, median, minimum and maximum where available. It does not request or publish owner names, parcel addresses, parcel IDs or individual parcel values. Aggregates are limited to the service response cap and are not appraisals.
- **Maryland Open Data:** public MD iMAP property service is queried opportunistically. Layer names and value-field availability can change; the integration reports unavailable rather than guessing a field.
- **Library of Congress Chronicling America:** searches public newspaper records for sale/classified references. Results are archive discoveries, not dated sale events. Publication date is stored as `publication_date`; it must never be used as a sale date.
- **Common Crawl:** continues through `historical_sales.py` with the Wayback Machine. It is an archive index, not a live listings feed. Only explicit event dates extracted from the archived page create historical sale pins.
- **National Weather Service:** the public API supplies Frederick-area near-term forecasts. The current integration displays forecast periods only; it does not claim to provide historical weather and does not influence property-value estimates, sale rankings or match scores.

These sources use no API keys and no paid services. Calls are best-effort, time-limited and independent. Do not bypass authentication, robots restrictions, service limits or published terms. The SDAT Real Property Search website is not scraped.


## Geoapify geocoding fallback

The collector can use Geoapify's Forward Geocoding API when the U.S. Census Geocoder cannot resolve a full public street address. Census remains first so successful Census matches retain their Census block-group GEOID for the aggregate property-context layer. Geoapify is called only for unresolved Census addresses, and results with low confidence are rejected. The request is biased toward Frederick, Maryland and filtered to the United States.

The API key is read only from the GitHub Actions secret `GEOAPIFY_API_KEY`. It is never placed in website JavaScript, generated public JSON, repository files, or log messages. Geocoding results are cached in the Actions cache to reduce repeat calls. If Geoapify is unset, over quota, unavailable, or returns an uncertain result, the event remains unmapped rather than receiving a guessed coordinate.

Geoapify documents a free plan of up to 3,000 geocoding requests per day without a credit card. The collector uses one request per uncached address that needs fallback geocoding; the project does not enable paid upgrades or paid services. See [Geoapify Forward Geocoding documentation](https://apidocs.geoapify.com/docs/geocoding/forward-geocoding/).


## Depop URL intake (manual only)

Attic Radar accepts direct HTTPS Depop product URLs through the website's Depop link-intake form. The form validates that a URL is on the Depop domain and has a product path, prevents duplicate URLs, and stores the link in the visitor's browser-local manual listing collection. Optional title, brand, price, category, notes and image URL fields are user-supplied. The interface labels these as user-supplied and marks URL-only records as not imported.

The form does **not** fetch Depop pages, scrape HTML, parse metadata, download seller images, or claim that a URL is a collected listing. Public visibility alone is not treated as permission for automated extraction. Depop's Selling API is private/partner-gated; automated collection must remain disabled unless Depop grants access and expressly authorizes the specific purposes, including data aggregation and visual similarity or machine-learning processing. No paid API, proxy, scraping service or hidden billing is introduced. Manual Depop records are stored locally in the browser and are not merged into scheduled eBay or RSS/Atom collection.
