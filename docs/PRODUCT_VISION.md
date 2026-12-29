# Attic Radar — original product vision and acceptance standard

## Purpose

Attic Radar is a personal, image-first vintage discovery and local-sale intelligence workspace. It should reduce the effort of searching many resale websites and local sale directories by bringing permitted listings, reference photos, saved finds, and sale-event information into one understandable dashboard.

It is intended to feel like a curated discovery tool, not a scraping console. The main screen should lead with useful finds and photos; collection diagnostics and settings belong in their own workspace.

## Discovery experience

The dashboard should help someone find vintage, 1990s/Y2K/2000s, alternative, streetwear, and other personally curated pieces across clothing, shoes, handbags, jewelry, and accessories.

A visitor should be able to:

- See image-first listing cards with price, title, condition, size when supplied, marketplace, and source freshness.
- Search everyday words, brand names, styles, and item descriptions.
- Filter by category, brand, marketplace, condition, price range, and whether a source photo exists.
- Sort by visual match, deal/opportunity, newest, or price.
- Open the original seller/listing page from a result.
- Tell active, sold, stale, unverified, or blocked-source data apart.
- See missing photos and weak matches as honest limitations, not hidden success claims.
- Save useful public listings to one shared Saved Finds list.

The inventory must never be padded with examples, placeholders, duplicated listings, or fabricated counts.

## Style boards and image matching

The named reference groups are:

1. Outfits
2. Twinkle Toes
3. Bags Baby
4. On Top
5. Bottom Bitches
6. WrightCountryQue (the approved boards from that account)

The website should preserve the real board/section attribution. It should not collapse every match into a generic board name.

Reference images should be compared to collected listing photos using actual image evidence. The interface must distinguish:
- A preliminary style/archetype suggestion.
- A weak visual resemblance.
- A qualified image-to-image match.
- A reused seller/reference photo or other quality warning.

A style suggestion must not count toward confirmed-match totals. Similarity is not proof of authenticity, brand identity, exact product identity, or condition.

The local image index is limited to the approved board folders and paths. Non-image files, duplicates, excluded sections, and unrelated folders should not silently become reference pins. A local photo only reaches the public site when it is present in the repository and therefore visible to GitHub Actions; committing it to this public repository makes it public.

## Marketplace and source coverage

The search workspace should contain direct live-search shortcuts on eBay, Mercari, and Depop, using a curated list of vintage and resale phrases plus a custom query input. Keep these links visually separate from collected product cards and source counts. The current catalog has 311 unique search terms and 933 destination links. Search-link availability does not imply permission to automate collection.


The goal is broad resale discovery, but source access must be permitted and honest.

The collector should:
- Prefer official APIs and public RSS/Atom feeds.
- Normalize records into one listing shape and deduplicate them.
- Preserve prior good records if a source fails or returns no usable rows.
- Stop when a provider blocks access or requires permission.
- Display the actual status and last-check message for every source.
- Avoid paid APIs, scraping credits, paid proxies, access-challenge bypasses, or subscription automation.

Direct seller search links are useful and should remain available when automated collection is not permitted. A search link is not a collected listing and must not inflate inventory counts. Depop, Etsy, eBay, and other providers must follow their current authorized interfaces and account approvals. Credentials alone do not imply permission for production access.

## Local sale intelligence

The local-sale experience is centered on Frederick, Maryland and the surrounding regional corridor. It should show publicly advertised estate sales, yard/garage sales, auctions, and verified historical sale records when the source provides usable dates and locations.

A user should be able to:
- Open the sale map from the main dashboard and use it on desktop or phone.
- Filter by radius, sale type, and date range.
- Switch to Today or the recent five-year history.
- Open the original source or archive record.
- Distinguish upcoming, ongoing, completed, historical, and approximate-location records.
- See direct links to sale directories when no permitted collection source exists.

Only source-backed public locations may become pins. Do not guess street addresses from a city, ZIP code, map center, or private context. If the advertiser withholds the address, preserve the event, dates, source URL, and release time, but keep the street address and coordinates null until publication. Named-neighborhood markers must be clearly labeled approximate.

Historical newspaper discoveries are not current sales. A newspaper publication date or archive-capture date is not a sale date; only an explicit date in the original notice can create a dated historical event.

## Shared saved finds

Saved Finds should be one public, shared list for all visitors. The list is one public shared list backed by Firebase Anonymous Authentication and Cloud Firestore. A visitor clicks a heart once; the browser silently authenticates anonymously, writes the save/remove operation, and receives real-time updates. Visitors do not sign in to GitHub or see an issue form. `data/favorites.json` is only the initial seed for an empty Firebase project.

Browser-only manual entries and local search settings remain local to that browser unless explicitly promoted into the public repository data.

## Collection visibility and trust

The site should display meaningful, data-derived counts for:
- Collected listings.
- Qualified Pinterest matches.
- Local sale events.
- Saved finds.
- Local vintage/thrift/antique directory records, where present.
- Source health and last successful refresh.

Every count needs a precise definition. For example, direct marketplace search links are not collected listings, style affinities are not qualified Pinterest matches, newspaper research leads are not sale pins, and blocked sources do not count as freshly collected.

## Public-data context and privacy

Optional Census/ACS and county GIS layers may provide broad-area planning context. They are aggregate geographic statistics, not individual property appraisals or profiles. Do not infer a particular resident's age, health, finances, household contents, likelihood of moving, or likelihood of selling. Do not build occupant dossiers, and do not derive sale leads from obituaries or private information.

## Product quality standard

“Works” means the action a control advertises is actually performed and the result is communicated clearly. A button that opens the wrong page, a save that looks complete before it is committed, a filter that ignores its selection, or a source that reports success after failing is a defect.

A release is ready only when:
- Unit and browser smoke tests pass.
- Python and website JavaScript checks pass.
- Every visible control is working or honestly disabled.
- Desktop and mobile layouts are usable.
- Data snapshots preserve previous good information and respect withheld locations.
- Collection, matching, favorites, and Pages deployment workflows are green.
- The published site is inspected after deployment, not inferred from source code alone.

The target is reliability and truthful behavior, not an unsupported claim that every marketplace will always be available or that every run will return a fixed number of listings.
