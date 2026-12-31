# Frederick-area newspaper and classifieds discovery

Attic Radar treats newspaper/classified discovery as a separate research stream from confirmed estate sales and yard-sale events.

## Sources and collection

The hourly collection workflow polls the public classified pages for:

- HoCoMo Freddie's Trading Post: its public category page includes antiques, collectibles, clothing, furniture, household items, and moving/garage/yard sales.
- The Catoctin Banner: its public classifieds page and category text.

The Frederick News-Post, Herald-Mail, and Carroll County Times are included as publisher-specific search targets. Their public pages do not expose a stable, clearly documented feed in this implementation, so Attic Radar provides direct publisher links and four targeted search-engine passes rather than pretending it can automatically collect their private or restricted marketplace data.

Each of the five publishers receives four searches:

1. Upcoming 90 days.
2. Past 365 days (a rolling year, with explicit date filters).
3. Yard/garage/estate sales, moving sales, auctions, and public sales.
4. Antiques, vintage, collectibles, furniture, and household goods.

The map page also has a manual search box with upcoming, past-year, and all-indexed-date modes.

## Poll button

The Refresh latest poll button reloads the latest data/public_sources.json snapshot without browser caching. The GitHub Actions collector refreshes that snapshot hourly. The button does not claim to start a new GitHub Actions run from a public browser, because no privileged GitHub token is exposed to visitors.

## Data quality and map safety

- Classified text is a lead, not a confirmed sale event.
- The page's collection timestamp is not represented as the advertisement's publication date or event date.
- No sale date, street address, or map coordinate is inferred.
- Classified leads are rendered in their own panel and are not merged into the sale-event map layer.
- Phone numbers and email addresses are removed from stored ad excerpts.
- Automated requests check each publisher's robots.txt, use a descriptive user agent, cap response size, and pause between publishers. If the policy cannot be checked or disallows access, the source is marked unavailable and its manual search links remain.
- No login, paid API, CAPTCHA bypass, or anti-bot evasion is used.

## Open-source approaches reviewed

The implementation uses standard-library HTML parsing and date-bounded search links rather than copying another project's crawler. Relevant public references include the Library of Congress' free JSON API and Chronicling America OCR documentation, plus Paperpress and the LOC Newspaper Navigator research project for historical newspaper workflows. Those projects are not bundled or vendored into Attic Radar.