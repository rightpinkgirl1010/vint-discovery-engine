# Attic Radar: reverse-engineering notes and feature map

Updated: 2026-12-31

This document records what was inspected, what was reused, what is already implemented, and what still needs engineering. It is deliberately honest about partial implementations.

## Product principles

- Zero required paid APIs, subscriptions, or hosted AI services.
- Public listings and search links must be real; never fabricate inventory, prices, seller details, or availability.
- Use official APIs, public feeds, RSS, and permitted sources. Do not bypass anti-bot controls or scrape sites that prohibit it.
- Keep shared Saved Finds global through the Cloudflare favorites API.
- Keep private fit profiles and preference signals separate by profile. Family-code sync is opt-in and the interface warns that anyone with the code can read the shared closet.
- Never turn approximate size or visual similarity into a guarantee of fit, authenticity, condition, or value.
- Exclude Sean, Sean John, Akademiks, and opaque mystery bundles. Baby Phat remains allowed.
- A lead from a historical newspaper is not a confirmed current sale. A public parcel/neighborhood clue is not an occupant dossier.
- Keep the interface calm, legible, responsive, image-led, and usable on a phone.

## Uploaded attic-radar-two.zip audit

The upload contains three standalone HTML files: `index.html`, `attic-radar.html`, and `face-off.html`. The radar page contains a very large embedded listing snapshot and loads `data/listings.json` afterward. The prototype includes useful interaction patterns:

- Radial/spiral layout: strongest visual matches appear closest to the center.
- Toggle between radar and list layouts.
- Search, category and price filtering.
- Find detail view with the listing photo beside its closest Pinterest reference.
- Wanted/Watching/Bought/Passed trunk concepts.
- Drag a find toward the trunk to keep it, or outside the radar to dismiss it.
- Saved searches and newly seen listing detection.
- Me/Sister profile switch, JSON trunk export/import, and CSV export.
- Discord webhook notification concept.
- Face-Off pair selection, keyboard arrows, undo, and brand preference counts.

The prototype is a useful interaction reference, not a production-ready data layer. It stores its trunk and profiles in one browser's `localStorage`; that does not synchronize two devices. The Discord webhook URL is stored in browser storage and called directly from the page, which exposes a secret to that browser and risks CORS failures. The embedded snapshot can become stale. Its sale index check also mishandles index zero, and it has no robust background notification system. These implementation details were not copied.

## Implemented in the current site

| Capability | Current implementation | State |
|---|---|---|
| Main discovery dashboard | `index.html`, `attic_radar_ui_v2.js` | Live |
| Public shared Saved Finds | Cloudflare Worker `/api/favorites` through `attic_radar_shared_favorites.js` | Live; global list |
| Fit Passport and closet | `passport.js`, Worker `/api/closet` | Live; family-code sync is opt-in; dashboard and Visual Radar refresh the shared profile while open |
| Basic fit guidance | Size label, shoe size/insole, waist and purchase feedback | Heuristic; not a fit guarantee |
| New size profile fields | Top, bottoms and dress sizes; preferred fit; approximate size comparison | Added |
| Shared claimed/watching/pass states | `deal_intel.js`, Worker `/api/deal-status` | Implemented |
| Bag price history and observed drops | `build_bag_intelligence.py`, `vintage_bag_radar.js` | Existing specialized tracker |
| General listing price history | `price_history.py`, `data/price_history.json`, `data/price_drops.json` | Added; records USD asking-price snapshots, daily unchanged observations, and detected reductions after repeated hourly collection |
| Auction bid history/reminders | Auction Radar extension, Chrome alarms and notifications | Works for saved auctions while extension is installed |
| Browser notifications on site | `notifications_panel.js` | Only while the site is open; not background push |
| Saved-search background alerts | Auction Radar extension service worker, `radar_watch.js`, Chrome alarms | Added; checks the public feed every 15 minutes while Chrome and the extension are running |
| Local sale map and area filters | `map.html`, `map_ui_v2.js` | Implemented |
| Weekend route planning | `route_planner.py`, map UI | Implemented for events with published coordinates/addresses |
| Marketplace search links | `marketplace_hunt_studio.js` and dashboard links | Manual search destinations; not automated scraping |
| Goodwill discovery | ShopGoodwill search destinations | Manual search; not a live Goodwill feed |
| Pinterest visual matching | `matching.py`, `vision.py`, `archetype_matcher.py` | Implemented; confidence and evidence are heuristic/model scores |
| Reverse Pinterest search | `index.html`, `docs/REVERSE-VISUAL-SEARCH.md`, `tests/test_reverse_pinterest_search.py` | Implemented: each reference can filter to exact, already-qualified matches; the old branch adds no missing search engine code |
| Model recognition | `model_recognition.py`, `model_recognition.js`, data library | Implemented conservatively from text aliases |
| Estate-photo discovery | `estate_visual_discovery.py`, visual discovery UI | Implemented |
| Property context | Collector, public parcel/Census context | Implemented with privacy limits |
| Historical newspaper leads | `location/public_sources.py`, `map.html`, `tests/test_public_sources.py` | Implemented through Library of Congress page-level OCR; leads remain unverified and separate from confirmed sales |
| Source/feed health | Source intelligence and collection status UI | Implemented |
| Visual Radar | `radar.html`, `radar.js` | Added; radar/list, search, category/price/fit filters, clear filters, swipe right to Wanted, swipe left to hide with Undo, shared saves, and Notion-ready CSV export |
| Personal trunk | `attic_radar_trunk.js`, `worker.js`, `radar.js` | Separate Me/Sister statuses, JSON share/import, CSV export, structured hunts, and new-match notices. Family-code auto-sync is committed to `main`; Worker deployment and live two-device verification are still pending |
| Near Frederick | `radar.html`, `radar.js`, `data/geocoded_sales.json` | Added; dynamic upcoming-sale radar with 10–100 mile radius, distance and compass direction from downtown Frederick; full Sale Map remains available |
| Price Watch | `price-watch.html`, `price-watch.js` | Added; displays observed price drops and tracked price histories |
| Face-Off | `face-off.html`, `face-off.js` | Added; local preference learning, shared winner saves |


The inspected `feat/reverse-pinterest-visual-search` branch is 4 commits ahead and 184 behind `main`. Its changed files are documentation, homepage UI/tests, and the exact-reference filter already present on `main`; it does not contain a separate reverse-image search engine to merge. The current feature searches collected, qualified matches only and does not search external marketplaces from a Pinterest URL.

## Open-source research and reuse policy

The goal is to reuse ideas and only reuse code when the license and technical fit are clear. No third-party code was copied into this feature pass.

| Project | License check | Useful design ideas | Decision |
|---|---|---|---|
| [OpenWardrobe](https://github.com/Adeity/OpenWardrobe) | MIT | Privacy-first wardrobe, outfit planner, wardrobe insights | Safe to study; no code copied |
| [LookBook](https://github.com/yosoytiara/LookBook) | MIT | Visual closet and outfit recommendations | Safe to study; no code copied |
| [Libre Closet](https://github.com/Lazztech/Libre-Closet) | AGPL-3.0 | Photo catalog, outfit builder, scheduling, offline-ready PWA | Ideas only; no code copied |
| [Closet Lint](https://github.com/stephthegeek/closetlint) | GPL-3.0 | Wishlist ranking, closet playground, packing lists, outfit history | Ideas only; no code copied |
| [FORMA](https://github.com/moritzlauper/forma) | No repository license declared in the inspected metadata | Explainable fit risk, low-confidence abstention, fit feedback and brand history | Do not copy code without permission; use general design ideas only |
| [Fitcheck](https://github.com/varun-gangadharan/fitcheck) | No repository license declared in the inspected metadata | Product-page fit risk and evidence presentation | Do not copy code without permission |

### Patterns worth building on

1. **Fit evidence, not size guessing:** combine a person's usual size, optional measurements, preferred cut, item label, seller measurements, and their own purchase feedback. When evidence is weak, say "can't tell" and ask the seller for measurements.
2. **Confidence-aware visual matching:** show the reference pin, matched listing, score, and corroborating attributes. Do not present a visual score as an exact product identity.
3. **A real wishlist/trunk:** shared saved items should be backed by the Cloudflare API. Local-only taste preferences are acceptable if clearly labeled as local.
4. **Offline/background notifications:** the Auction Radar extension uses a Manifest V3 service worker, alarms, and Chrome notifications for auction deadlines and now supports saved Attic Radar searches. It checks the public listing and price-drop snapshots every 15 minutes, establishes baselines before alerting, deduplicates listing/drop IDs, and opens Visual Radar or Price Watch with the search prefilled. Chrome must still be running; a website tab alone cannot reliably notify after it is closed.
5. **Closet intelligence:** outfit planning, wear history, packing lists, and "what goes with what" are good future directions, but should not become a second giant app before discovery, fit, and saving are reliable.

### Full product contract and current status

### Discovery and shopping

- Collect vintage listings from authorized feeds, public APIs, RSS, and permitted sources.
- Show listing photos, prices, source names, and direct seller links.
- Rank listings against Pinterest reference images with visual similarity and attribute evidence.
- Offer both a visual radar and a readable list.
- Support search, brand, category, price, and Fit Passport-aware fit filters.
- Keep the configured visual model score authoritative; Face-Off preferences are only a small reranking signal.
- Exclude Sean, Sean John, Akademiks, and mystery listings throughout collection and discovery.

### Personalization and decisions

- Fit Passport stores each person's clothing and shoe sizes and gives approximate fit guidance.
- Face-Off compares two finds, learns brand preferences locally, and can save the winner to shared finds or the personal trunk.
- The personal trunk separates Me and Sister and supports Wanted, Watching, Bought, Passed, and Not for me.
- Trunks can be exported/imported as JSON and exported as CSV.
- Swipe right adds to Wanted; swipe left marks Not for me; both can be undone immediately.
- Saved hunts preserve query, brand, category, maximum price, and fit mode. New matches are flagged when Radar opens.

### Local sales and research

- Near Frederick mode shows upcoming geocoded sales by distance and compass direction from downtown Frederick, with an adjustable radius.
- The full Sale Map supports date/type/radius filters, route planning, and public property context.
- Estate-photo discovery, vintage bag intelligence, model recognition, historical newspaper OCR leads, and property-context research remain separate from confirmed sale events.
- Newspaper publication dates are never represented as sale dates; OCR leads do not receive inferred addresses or map pins.

### Alerts, exports, and operations

- Shared favorites are stored centrally so visitors see the same saved-find list.
- The Chrome extension supports background search/price alerts and computer notifications while Chrome is running.
- CSV exports support Notion import.
- Source health and collection status should remain visible.
- Price-watch and price-drop logic are implemented; the first general price-history baseline still depends on a successful collection run.

### Explicitly incomplete

- Personal trunk auto-sync code is now committed to `main` and reuses the opt-in Fit Passport family code. It is not live until the updated `attic-radar-api` Worker is deployed and two-device sync is verified. Fit Passport and trunk sync both require the same family code; anyone who knows it can read the shared profiles and trunk.
- Discord notifications need a server-side Worker secret and authenticated endpoint. A webhook must never be stored in browser local storage.
- A true arbitrary-photo or pasted-link search flow with crop-region selection is not yet built. Existing visual matching uses collected listings and Pinterest references.
- Goodwill/marketplace automation is limited to authorized APIs, feeds, and manual search links. No anti-bot bypass or restricted scraping.
- The extension's saved searches still need structured size/category/brand/price filters; Visual Radar's own saved hunts already support these.
- Notion export is CSV, not direct Notion API sync.
- Browser notifications cannot run when the browser/extension process is fully closed.
- Fit estimates remain approximate until seller measurements are available.

### Product constraints

- Keep hosting and required services free where possible; do not introduce mandatory paid APIs.
- Respect robots.txt, terms, rate limits, and source permissions.
- Never invent sale dates, addresses, coordinates, prices, or fit certainty.
- Keep the interface mobile-friendly, calm, readable, and free of emoji.

## Uploaded attic-radar-two prototype review

The supplied `attic-radar-two.zip` was inspected. It contains the Radar and Face-Off HTML prototypes with an embedded listing snapshot. The useful interaction patterns were ported into the live-feed application rather than copying the stale embedded listing dump:

- Personal Me/Sister trunks with Wanted, Watching, Bought, Passed, and Not for me statuses.
- JSON file export/import, plus CSV export.
- Saved hunts with a baseline of already-seen matches and new-match notices when Radar opens.
- Swipe right to Wanted and swipe left to Not for me, both undoable.
- Near Frederick mode using the current geocoded sale feed, not the prototype's hard-coded sale array.
- Face-Off brand choices now provide a small reranking signal in My taste.
- Fit Passport profile selection is aligned with the selected trunk person.

The prototype stores a Discord webhook directly in browser local storage and sends to it from the page. That part was intentionally not copied: a webhook URL is a secret and needs a server-side Worker secret and authenticated notification endpoint.

## Marketplace UX references

These are product patterns, not code copied from the services:

| Reference | Observed pattern | Attic Radar implication |\n| [Gem](https://apps.apple.com/us/app/gem-search-vintage/id1459900557) | Unified secondhand search, saved searches, image search, and size/location/decade filters | Keep one inventory view but expose useful structured filters and saved-hunt alerts. |
| [Beni](https://shopbeni.com/) | Import Pinterest boards and camera-roll folders, then search resale inventory against those references; browser extension saves | Improve pin ingestion and arbitrary-image search without copying its service or scraping restricted marketplaces. |
| [Sellpy](https://www.sellpy.com/blog/sellpy-shopping-guide-6-hacks) | Granular measurements, saved-search alerts, price-drop favourites, and similar-item discovery | Add evidence-aware measurements and clear alerts; do not promise a fit from a label alone. |
| [Outfind](https://play.google.com/store/apps/details?id=app.outfind) | Private wardrobe, duplicate avoidance, price tracking, and back-in-stock alerts | Future closet should identify possible duplicates and track watched listing changes while keeping personal wardrobe data private. |
|---|---|---|
| [Depop saved searches](https://depophelp.zendesk.com/hc/en-gb/articles/360019648117-Saved-Searches) | Save searches with size, brand, and price; weekly alerts; saved searches cannot be edited | Next alert upgrade: structured, editable size/category/brand/maximum-price filters instead of phrase-only searches |
| [eBay saved searches](https://www.ebay.com/help/buying/finding-items-managing-purchases/save-search?id=4051&ra=true) | Saved searches can be edited with price, color, and listing-type filters; new-listing alerts | Preserve editable searches and let one search combine text with hard filters |
| [Pinterest visual search](https://help.pinterest.com/en/article/use-visual-search-features) | Select and resize a region of a Pin, search that object, then refine with keywords | Future visual-search upgrade: crop a bag/shoe/clothing region from a Pin and rerank on that region rather than the full image |
| [Google Lens shopping](https://blog.google/products-and-platforms/products/shopping/visual-search-lens-shopping/) | Image search can identify products and surface price, deals, reviews, and retailers | Price Watch now tracks observed prices in our own feed; cross-retailer price comparison is a separate future feature |
| [Depop ranking explanation](https://depophelp.zendesk.com/hc/en-gb/articles/9422984899985-How-Depop-ranks-search-results-and-recommends-listings) | Relevance, popularity, seller location, shopping habits, sizes, prices, and recency all contribute | Our current ranker uses visual/attribute evidence, user feedback reranking, and listing metadata; it does not train model weights or have reliable cross-marketplace popularity signals |

## Remaining work, in priority order

1. Finish full browser regression testing against the production listing feed, especially mobile swipes, image failures, shared-save retry behavior, and the Near Frederick sale mode.
2. Improve fit confidence with seller measurements and category-specific size parsing. Current Fit Passport guidance is a heuristic, not a fit guarantee.
3. Wait for the next successful collection to establish the first general-price baseline; verify the price history and price-drop files afterward.
4. Test the packaged extension in an actually installed Chrome profile. Add structured saved-search filters to the Chrome extension watcher. Visual Radar's page-level hunts now save query, brand, category, maximum price, and Fit Passport fit mode.
5. Add Discord alerts through a server-side Worker secret and authenticated notification endpoint. Do not store webhook URLs in browser local storage.
6. Build a true user-photo or pasted-link visual search flow with object-region cropping and text refinements. Current visual matching ranks the collected inventory against existing Pinterest references; it does not yet accept arbitrary new photos as live queries.
7. Expand Goodwill and marketplace coverage only through official APIs, feeds, or permitted manual search links. Do not bypass anti-bot controls or scrape restricted pages.
8. Personal trunk family-code sync is implemented in repository code through `/api/trunk`, with timestamped status updates and hunt-list updates. The production Worker must be redeployed before it is active; JSON export/import remains the backup.
9. The reverse-Pinterest branch has been reviewed; its exact-reference filter and documentation are already on `main`. The Frederick newspaper OCR feature is also merged into `main`.


## Validation rules

- Run Python unit tests and compile checks.
- Run `node --check` on every new/changed browser script.
- Run the Fit Passport and discovery-page regression tests.
- Verify the Pages deployment separately from tests; a green deployment does not prove the Worker, external feeds, or browser notifications are working.
- Report test results by workflow/run and do not describe queued or running checks as passed.
