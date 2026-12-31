# Frederick-area newspaper and classifieds discovery

Attic Radar treats newspaper/classified discovery as a separate research stream from confirmed estate sales and yard-sale events.

## Sources and collection

The hourly collection workflow polls the public classified pages for:

- HoCoMo Freddie's Trading Post: its public category page includes antiques, collectibles, clothing, furniture, household items, and moving/garage/yard sales.
- The Catoctin Banner: its public classifieds page and category text, plus a direct link to its 2026 monthly back-issue archive.

The Frederick News-Post, Herald-Mail, and Carroll County Times are included as publisher-specific search targets. Their public pages do not expose a stable, clearly documented feed in this implementation, so Attic Radar provides direct publisher links and four targeted search-engine passes rather than pretending it can automatically collect their private or restricted marketplace data.

Each of the five publishers receives four searches:

1. Upcoming 90 days.
2. Past 365 days (a rolling year, with explicit date filters).
3. Yard/garage/estate sales, moving sales, auctions, and public sales.
4. Antiques, vintage, collectibles, furniture, and household goods.

The map page also has a manual search box with upcoming, past-year, and all-indexed-date modes.

A separate verified-event seed file now adds 40 source-backed public sale/auction records across 2026 and the New Year window: 28 completed 2026 events and 12 ongoing/upcoming auctions, sourced from Frederick News-Post notices, local sale listings, Reddit public event posts, and regional auction calendars. Records are only eligible for a map pin when the source provides an explicit event date and a public event/venue address; the existing geocoder still has to resolve the address before a coordinate appears.

## Poll button

The Refresh latest poll button reloads the latest data/public_sources.json snapshot without browser caching. The GitHub Actions collector refreshes that snapshot hourly. The button does not claim to start a new GitHub Actions run from a public browser, because no privileged GitHub token is exposed to visitors.

## Data quality and map safety

- Classified text is a lead, not a confirmed sale event.
- The page's collection timestamp is not represented as the advertisement's publication date or event date.
- No sale date, street address, or map coordinate is inferred.
- Unverified classified leads are rendered in their own panel and are not merged into the sale-event map layer. Separately reviewed event records with explicit dates and venue addresses are stored in data/verified_local_sale_seeds.json and flow through the existing geocoder.
- Phone numbers and email addresses are removed from stored ad excerpts.
- Automated requests check each publisher's robots.txt, use a descriptive user agent, cap response size, and pause between publishers. If the policy cannot be checked or disallows access, the source is marked unavailable and its manual search links remain.
- No login, paid API, CAPTCHA bypass, or anti-bot evasion is used.

## Open-source approaches reviewed

The implementation uses standard-library HTML parsing and date-bounded search links rather than copying another project's crawler. Open-source approaches reviewed:

- [Library of Congress Newspaper Navigator](https://github.com/LibraryOfCongress/newspaper-navigator): public-domain code (Unlicense) for visual newspaper exploration and advertisement/image discovery. The repository is archived, so it is a reference, not a live dependency.
- [Paperpress](https://github.com/nealcaren/paperpress) (MIT): page-by-page newspaper OCR, searchable archives, and citation-ready CSV/JSONL exports. Not installed in the hourly collector because it requires Tesseract and a much heavier OCR/model stack; no code is copied or bundled.
- [Newspaper4k](https://github.com/AndyTheFactory/newspaper4k) (MIT): article and metadata extraction for news sites. Not added as a dependency because classified-page parsing only needs a small amount of structured text.
- [OCRmyPDF](https://github.com/ocrmypdf/OCRmyPDF): MPL-2.0 OCR pipeline. It requires a heavier local OCR toolchain, so it is not installed in the hourly GitHub Pages collector.

No third-party project code or model weights are vendored. The current code uses the LOC public API, existing Wayback/Common Crawl archive logic, a stdlib HTML parser, and manual search links.