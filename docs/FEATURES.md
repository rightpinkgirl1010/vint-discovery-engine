# Attic Radar expansion: implementation status

The Pinterest, visual matching and Census context foundations described here are in `main`. The sale discovery and mapping expansion is being integrated into the production dashboard and collector.

## Implemented in this branch

- Read-only Pinterest API v5 importer for boards available to the authorized account. It preserves each board name and uses pin image URLs for comparison.
- Existing local `Pins/` and `pins/` folders remain supported. Subfolder names are retained as board labels.
- Visual ranking helper returns up to five matches per listing, with each match's board, similarity score, image URL, and pin URL.
- Listing cards show the board names and similarity percentages for the additional visual matches.
- Explicitly sold listings are hidden from discovery, but remain visible in Saved finds when the browser has saved them.
- Census geocoding helper converts a publicly advertised sale address into coordinates and a Census block-group GEOID.
- ACS 2024 5-year block-group context helper returns aggregate householder age-by-tenure, median year built, median income and median owner-occupied value, retaining margins of error.
- A separate integration test workflow runs offline unit tests and Python compilation on the integration branch. It does not run the collector or deploy the site. It does not run the collector or deploy the site.
- New integrations are opt-in. Missing Pinterest credentials do not block collection.

## Configuration

Add this repository Actions secret only after reviewing Pinterest's developer terms and authorizing a read-only app:

- `PINTEREST_ACCESS_TOKEN` (preferred), `PINTREST_API_KEY_TOKEN`, or `PINTEREST_API_KEY_TOKEN`: OAuth access token with permission to read the account's boards and pins. Do not paste it into code or commit it. An app/client key alone is not an access token.

Census API requests do not require a key for normal small-volume requests.

## Important limits / not yet implemented

- The Census and geocoding modules are foundations only. The current collector and Sales interface do not yet call them, persist their context, or render a neighborhood heat map.
- No individual tenant, owner, resident, or household profiles are collected. ACS data is aggregated to block groups and must never be treated as evidence about a particular property's contents.
- There is no estate-sale directory crawler yet. EstateSales.NET, EstateSales.org, AuctionZip/HiBid, Craigslist, local classifieds, newspaper classifieds, yard/garage sale calendars, thrift stores and antique shops are still links/manual entry unless a permitted feed/API is configured.
- Pinterest API integration requires a valid token, correct scopes, and an account that can access the boards. API permissions, quotas and image availability must be tested against the user's actual account.
- Automatic image search across every external marketplace is not enabled. This branch matches listing photos collected by currently configured sources against Pinterest references.
- Multi-photo estate-sale galleries, image-level results, and sale-level visual match grouping still need a dedicated sale-photo ingestion model.
- The heat map must use aggregate indicators and observed public sale activity, with transparent weights and ACS margins of error. It must not use inferred household wealth or age to profile residents.
- Geocoding should be cached and limited to public advertised sale addresses. Do not use bulk public Nominatim for high-volume geocoding.

## Validation

The branch's `.github/workflows/feature-tests.yml` runs:
- `python -m unittest discover -s tests -v`
- `python -m compileall -q ...`

A green run verifies offline tests and syntax only. It does not prove Pinterest authorization, Census live API access, provider permissions, or production deployment. Those require separate live checks after configuration.


## Sale discovery and mapping

The dedicated `map.html` page reads the collector's separate `sales` array. Publicly advertised full street addresses are geocoded through the keyless U.S. Census Geocoder; only coordinates and block-group GEOID are retained. A SHA-256 address hash caches results between collection runs. The map supports radius/type filters, a sale-event density layer, and direct search destinations for sources without a permitted feed/API. Optional ACS neighborhood context is expressed as published ranges with margins of error, never medians. See [SALE-DISCOVERY.md](SALE-DISCOVERY.md).
