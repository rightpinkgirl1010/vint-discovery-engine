# Attic Radar expansion: implementation status

The Pinterest, visual matching and Census context foundations described here are in `main`. The sale discovery and mapping expansion is being integrated into the production dashboard and collector.

## Implemented in this branch

- Read-only Pinterest API v5 importer (`pinterest/api.py`) scoped to 5 target boards (`outfits`, `twinkle toes`, `bags baby`, `on top`, and `bottom bitches`), globally excluding the `Baby Me` (`baby me`) section, with a 3,000-pin cap (`max_pins_per_board=3000`, `max_total_pins=3000`). It preserves each board name and uses pin image URLs for comparison.
- Existing local `Pins/` and `pins/` folders remain supported. Subfolder names are retained as board labels.
- Visual ranking helper returns up to five matches per listing, with each match's board, similarity score, image URL, and pin URL.
- Listing cards show the board names and similarity percentages for the additional visual matches.
- Saved finds use the public Cloudflare D1 + Worker list when a Worker URL is deployed in `data/favorites_config.json`; all visitors can add/remove and see the same IDs. If no Worker URL exists, the site clearly falls back to device-only localStorage and does not claim cross-visitor sync. See `docs/shared-favorites-setup.md`.
- Explicitly sold listings are hidden from discovery, but remain visible in Saved finds when the browser has saved them.
- Census geocoding helper converts a publicly advertised sale address into coordinates and a Census block-group GEOID.
- ACS 2024 5-year block-group context returns aggregate median income, median owner-occupied home value and estimated housing construction year. The map renders visible dotted boundaries, selectable blue-to-red value coloring and stronger fill for older housing; it does not collect or display resident age.
- A separate integration test workflow runs offline unit tests and Python compilation on the integration branch. It does not run the collector or deploy the site.
- New integrations are opt-in. Missing Pinterest credentials do not block collection.

## Configuration

Add repository Actions secrets only after reviewing provider terms and authorizing access. Never paste secrets into code or commit them.

### Pinterest importer (`pinterest/api.py`)

- `PINTEREST_ACCESS_TOKEN` (preferred), `PINTEREST_API_KEY_TOKEN`, or `PINTREST_API_KEY_TOKEN`: OAuth access token with permission to read the account's boards and pins. An app/client key alone is not an access token.

### Collector and eBay Browse API (`collector.py`, `ebay_api.py`)

- `EBAY_CLIENT_ID` and `EBAY_CLIENT_SECRET`: GitHub Actions secrets for the official eBay Browse API (`client_credentials` OAuth grant in `ebay_api.py`). Production access is approval-based; when unset, eBay status is reported as `not_configured`.
- `PIN_MATCH_BATCH_LIMIT`: Optional integer controlling how many listing photos are processed per Pinterest image-matching batch run (defaults to `240`, clamped between `1` and `1000`).
- `COLLECT_STAGE`: Optional pipeline stage selector for `collector.py` (defaults to `all`, case-insensitive). Supported stages: `all`, `marketplace` (skips reference loading and exits after checkpoint), `match` (runs image matching and exits non-zero on error, writing `failed=true` to `GITHUB_OUTPUT`), and `research` (reuses the marketplace checkpoint for research and historical archive lookup).

### Optional Cloudflare Workers (`worker/favorites.mjs`, `worker/ebay-deletion.js`)

These are only needed if you deploy the optional Cloudflare Workers; the default website requires zero Cloudflare setup for saved finds.

- `DB` (`worker/favorites.mjs`): Cloudflare D1 database binding storing the `favorites` table (required for `/api/health` and `/api/favorites`; returns HTTP `503` if missing).
- `ALLOWED_ORIGINS` (`worker/favorites.mjs`): Optional comma-separated list of allowed CORS origins. Defaults to the project's GitHub Pages origin (`rightpinkgirl1010.github.io` over HTTPS); disallowed `Origin` headers receive HTTP `403`.
- `VERIFICATION_TOKEN` (`worker/ebay-deletion.js`): Secret concatenated with `challenge_code` and `ENDPOINT_URL` to compute the SHA-256 `challengeResponse` for eBay GET verification.
- `ENDPOINT_URL` (`worker/ebay-deletion.js`): Full public URL of the eBay Marketplace Account Deletion Worker endpoint, used in SHA-256 GET challenge verification.
- `EBAY_ID` and `EBAY_SECRET` (`worker/ebay-deletion.js`): eBay application credentials used by the Worker to request an OAuth token and fetch notification public keys for ECDSA signature verification (separate from `EBAY_CLIENT_ID` / `EBAY_CLIENT_SECRET` used by `ebay_api.py`).

Census API requests do not require a key for normal small-volume requests.

## Important limits / not yet implemented

- Census context is aggregated to block groups, never an individual tenant, owner, resident, or household profile. It must not be treated as evidence about a particular property's contents or its residents' age or plans.
- There is no estate-sale directory crawler yet. EstateSales.NET, EstateSales.org, AuctionZip/HiBid, Craigslist, local classifieds, newspaper classifieds, yard/garage sale calendars, thrift stores and antique shops are still links/manual entry unless a permitted feed/API is configured.
- Pinterest API integration requires a valid token, correct scopes, and an account that can access the boards. API permissions, quotas and image availability must be tested against the user's actual account.
- Automatic image search across every external marketplace is not enabled. This branch matches listing photos collected by currently configured sources against Pinterest references.
- Multi-photo estate-sale galleries, image-level results, and sale-level visual match grouping still need a dedicated sale-photo ingestion model.
- Do not infer resident age, likelihood of death, moving, or selling from neighborhood data. Do not derive sales leads from obituaries; community posts may be used only when they explicitly and publicly advertise a sale through an authorized source.
- Geocoding should be cached and limited to public advertised sale addresses. Do not use bulk public Nominatim for high-volume geocoding.

## Validation

The branch's `.github/workflows/feature-tests.yml` runs:

- `python -m unittest discover -s tests -v`
- `python -m compileall -q ...`

A green run verifies offline tests and syntax only. It does not prove Pinterest authorization, Census live API access, provider permissions, or production deployment. Those require separate live checks after configuration.

## Sale discovery and mapping

The dedicated `map.html` page reads the collector's separate `sales` array. Publicly advertised full street addresses are geocoded through the keyless U.S. Census Geocoder; only coordinates and block-group GEOID are retained. A SHA-256 address hash caches results between collection runs. The map supports radius/type filters, a sale-event density layer, and direct search destinations for sources without a permitted feed/API. Optional ACS neighborhood context is expressed as published ranges with margins of error, never medians. See `SALE-DISCOVERY.md`.
