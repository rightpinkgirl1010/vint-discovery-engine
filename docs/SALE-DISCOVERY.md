# Sale discovery and mapping

## No-key functionality in this release
- The dashboard provides a working in-page navigation handler and a direct map link. The map can show a sale-density overlay when geocoded sale events are present; it cannot render a meaningful heatmap from an empty event set.
- Leaflet + OpenStreetMap tiles render the sale map without a map API key. Keep visible attribution, use the official tile URL, respect browser caching, and do not prefetch or bulk-download tiles. See https://operations.osmfoundation.org/policies/tiles/.
- An optional heat layer visualizes the density of the geocoded public sale events currently shown on the map. It does not use resident attributes or infer household contents.
- The U.S. Census Bureau Geocoder geocodes full, publicly advertised street addresses without an API key. When the street address is withheld but the advertiser supplies a named neighborhood, OpenStreetMap Nominatim is used to find an explicitly labeled approximate neighborhood center. The map renders that as a bullseye, not an address pin, and refreshes it to an address-level pin when the listing later publishes the street address. City- or ZIP-only records are never assigned a guessed point. Neighborhood lookups are cached and throttled to comply with Nominatim's public-service usage expectations.
- The collector classifies sale-event records, geocodes explicit street addresses or named neighborhoods, caches results using one-way SHA-256 keys, and measures distance from Frederick, Maryland. Address-level and neighborhood-level precision are stored separately. Default radius: 50 miles.
- The map links directly to local estate-sale, yard-sale, classified and auction search pages. These are user-operated searches, not automatic crawlers.

## Source restrictions and direct alternatives
- EstateSales.NET is for traditional estate sales and liquidation auctions; its FAQ says it does not accept ordinary yard/garage sales: https://www.estatesales.net/help/frequently-asked-questions
- YardSales.com terms prohibit automated access, scripts and crawlers: https://www.yardsales.com/signup/
- HiBid terms prohibit scraping, harvesting and automated extraction: https://hibid.com/home/termsofuse
- Craigslist is a direct search link only in this release. RSS availability has changed over time; do not assume a feed endpoint is stable.
- EstateSales.org, AuctionZip, Yard Sale Search and Yard Sale Sleuth are direct search destinations, not automated connectors.

## Adding a permitted RSS source
The existing RSS/Atom connector can be configured for calendars whose owners permit automated feed consumption. Add a feed only after checking the source's terms and robots rules. Prefer feed records that expose explicit event date and street-address fields. Do not infer an address from a city, ZIP code, map center or vague location text.

Example placeholder:
```json
{
  "feeds": [
    {
      "name": "Permitted local sale calendar",
      "url": "https://example.org/public-sales.rss",
      "kind": "sale",
      "include": ["estate sale", "yard sale", "garage sale", "auction"]
    }
  ]
}
```

## Credentials and alternatives

EstateSales.net has no buyer-facing public API. Its public sales can be queried through the separate Scavio EstateSales.net API integration. This is optional and requires a Scavio API key; it is not an official EstateSales.net API. The connector requests the nearest regional sales for ZIP 21701 by default (override with the `ESTATESALES_ZIP` Actions variable). It stores only public sale information returned by that service. Private listings may provide only city/ZIP and therefore cannot receive a map pin; company sale addresses and coordinates are only present when EstateSales.net has released them. See https://scavio.dev/docs/estatesales-sales.


| Provider / feature | Credential or approval | How to obtain | No-key alternative |
|---|---|---|---|
| Map tiles (Leaflet + OpenStreetMap) | No API key. Public tiles are best-effort, not an SLA. | Use Leaflet with the official OSM tile endpoint and visible attribution; follow the tile policy. | No-key option already integrated. For higher traffic or guaranteed service, select a tile provider under its own terms or self-host. |
| Pinterest API | OAuth token and app access | Apply for a Pinterest developer app, request read scopes, authorize your account, then store the token as Actions secret `PINTEREST_ACCESS_TOKEN` (or `PINTREST_API_KEY_TOKEN` / `PINTEREST_API_KEY_TOKEN`). The value must be an OAuth access token, not only an app/client key. | Local `Pins/` folders and direct Pinterest board links remain available. |
| eBay Browse API | Production keyset and Buy API eligibility | Create a developer account and apply for production Buy API access; save `EBAY_ID` and `EBAY_SECRET` as Actions secrets. Approval is not guaranteed. | Direct eBay search links and permitted RSS feeds. |
| Apify marketplace actor (Poshmark, Mercari, Depop, Vinted) | Apify account token; actor/proxy usage can cost money | Create an Apify account, review actor terms/pricing, save `APIFY_TOKEN`, and enable `ENABLE_APIFY_COLLECTION` only after checking per-run costs. | Direct marketplace search pages. |
| SearchAPI Facebook Marketplace | SearchAPI.io key and paid quota | Create an account, select the Facebook Marketplace engine, save `SEARCHAPI_KEY`, then enable `ENABLE_FACEBOOK_COLLECTION`. | Direct Facebook Marketplace browser search; login may be required. |
| Census ACS Data API | API key required for ACS data queries as of 2026 | Request a key at https://api.census.gov/data/key_signup.html and store it as Actions secret `CENSUS_API_KEY`. | Download published ACS 5-year block-group tables and process locally, or omit demographic context. |
| EstateSales.NET | Optional Scavio API key (`SCAVIO_API_KEY`); this is a third-party data API, not an official EstateSales.NET buyer API. | Create a Scavio account and store the key as an Actions secret. Review quota and pricing before enabling. | Direct EstateSales.net search link remains available. |\n| YardSales.com / HiBid | Automated access restrictions apply; no permitted feed integrated. | Ask each provider for written API/feed permission or a licensed data agreement. | Direct search links are included; no unauthorized scraping. |

## Privacy and interpretation
- Frederick center is the search origin; the default radius is 50 miles.
- Census Geocoder coordinates are interpolated address-range matches, not parcel centroids or survey-grade coordinates.
- Only publicly supplied location information is geocoded. A named-neighborhood bullseye is an approximate neighborhood center, not the sale address or a parcel location. City/ZIP-only records remain unpinned. The cache key is a one-way hash; the input address/neighborhood is not copied into the cache.
- ACS, if enabled later, must remain aggregate block-group context with published ranges and margins of error. Structure age uses Census year-built bands, household income uses B19001 income bands, owner-occupied home value uses B25075 value bands, and householder age uses 55–59, 60–64, 65–74, 75–84 and 85+ bands split by tenure. No neighborhood medians are used. It must not be used to infer the possessions, age, wealth or value of any individual household.
- OpenStreetMap tiles require attribution and must not be bulk-downloaded.
