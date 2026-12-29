# Sale discovery and mapping

## No-key functionality in this release
- The dashboard provides a working in-page navigation handler and a direct map link. The map can show a sale-density overlay when geocoded sale events are present; it cannot render a meaningful heatmap from an empty event set.
- Leaflet + OpenStreetMap tiles render the sale map without a map API key. Keep visible attribution, use the official tile URL, respect browser caching, and do not prefetch or bulk-download tiles. See https://operations.osmfoundation.org/policies/tiles/.
- An optional heat layer visualizes the density of the geocoded public sale events currently shown on the map. It does not use resident attributes or infer household contents.
- The U.S. Census Bureau Geocoder geocodes full, publicly advertised street addresses without an API key. When the street address is withheld but the advertiser supplies a named neighborhood, OpenStreetMap Nominatim is used to find an explicitly labeled approximate neighborhood center. The map renders that as a bullseye, not an address pin, and refreshes it to an address-level pin when the listing later publishes the street address. City- or ZIP-only records are never assigned a guessed point. Neighborhood lookups are cached and throttled to comply with Nominatim's public-service usage expectations.
- The collector classifies sale-event records, geocodes explicit street addresses or named neighborhoods, caches results using one-way SHA-256 keys, and measures distance from Frederick, Maryland. Address-level and neighborhood-level precision are stored separately.
- The map defaults to a 75-mile search radius and supports 10, 25, 50, 75 and 100 miles. It links to local estate-sale search pages and manual garage/moving classifieds across Frederick, Baltimore, Washington, western and central Maryland, and Northern Virginia.
- Search and classified links are user-operated pages, not collected events or automatic crawlers. Only dated events with a source-backed address or named neighborhood can become map pins.

## Source restrictions and direct alternatives
- EstateSales.NET is for traditional estate sales and liquidation auctions; its FAQ says it does not accept ordinary yard/garage sales: https://www.estatesales.net/help/frequently-asked-questions
- YardSales.com terms prohibit automated access, scripts and crawlers: https://www.yardsales.com/signup/
- HiBid terms prohibit scraping, harvesting and automated extraction: https://hibid.com/home/termsofuse
- Craigslist is a direct search link only in this release. RSS availability has changed over time; do not assume a feed endpoint is stable or automate collection without confirming current terms and permissions.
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

The collection policy is deliberately zero-cost: the collector does not use paid scraping services, paid APIs, proxies, or subscription search endpoints. See [FREE_COLLECTION_POLICY.md](FREE_COLLECTION_POLICY.md). Optional Pinterest and geocoding credentials are documented with their respective integrations; classified searches remain manual unless a source publishes a permitted RSS/Atom feed.

## Privacy and interpretation
- Frederick center is the search origin; the map defaults to 75 miles and supports up to 100 miles.
- Census Geocoder coordinates are interpolated address-range matches, not parcel centroids or survey-grade coordinates.
- Only publicly supplied location information is geocoded. A named-neighborhood bullseye is an approximate neighborhood center, not the sale address or a parcel location. City/ZIP-only records remain unpinned. The cache key is a one-way hash; the input address/neighborhood is not copied into the cache.
- The map's ACS context is aggregate block-group data only: median household income, median owner-occupied home value, and estimated housing construction year. It is not an individual appraisal or a profile of residents; resident age and age-related sale predictions are not collected or displayed.
- Do not derive sale leads from obituaries or identify bereaved households. Reddit and other community content are not crawled; only explicit, public sale advertisements may be considered through an authorized source or user-operated search.
- OpenStreetMap tiles require attribution and must not be bulk-downloaded.
