# Attic Radar

Live site: https://rightpinkgirl1010.github.io/vint-discovery-engine/

Attic Radar is a personal vintage-discovery dashboard. It collects permitted public shop feeds and configured marketplace results, compares listing photos with Pinterest references, and displays publicly advertised local sales and research.

## Public data and Git history

- The repository is public. The GitHub Pages website and its published JSON data are public.
- **Current behavior: `data/listings.json` is committed to Git history.** Collection and Pinterest workflows save snapshots to `main`. Older versions may remain retrievable from earlier commits even when listings disappear from the current snapshot.
- The current website hides listings marked unverified by default, but that is a display filter only. It does not make the underlying public JSON private.
- No history rewrite or bulk deletion of prior listing snapshots is configured. Rewriting public history is a separate, disruptive decision and is not part of this change.
- Never store passwords, private messages, account identifiers, or private personal information in listing data, source configuration, or this repository.

## Collection and publication

The scheduled **collect** workflow runs hourly. It:
1. Reads the previous saved snapshot.
2. Collects enabled shop feeds and marketplace sources.
3. Saves a non-empty marketplace checkpoint before slower research begins.
4. Runs research and updates source-health information.
5. Saves the completed snapshot and deploys the website.

The Pinterest matching workflow runs separately, in batches of up to 240 listing photos, and republishes the site after it saves updated match results. The **deploy-pages** workflow also deploys when the relevant website/data changes are committed.

A green workflow check means that workflow completed. It does **not** mean every source returned listings. Check source health in **Settings → Collection control** on the website. A source may report `ok`, `partial`, `empty`, `off`, `blocked`, `unavailable`, or `not_configured`.

Listings retained after a source is disabled or cannot be checked are marked unverified. They are historical snapshots, not proof that the seller still has an item. Confirm current price and availability on the original seller page.

## eBay: official Browse API only

The old eBay rendered-search collector is removed. Attic Radar does not scrape eBay search pages, retry access blocks, or bypass challenges.

The eBay integration uses the official Buy Browse API application OAuth flow. Add these GitHub Actions repository secrets to configure it:

- `EBAY_CLIENT_ID`: eBay Developer Program application client ID.
- `EBAY_CLIENT_SECRET`: matching application client secret.

Production access to eBay Buy APIs may require eBay approval/partner eligibility. Developer keys alone do not guarantee production access. If credentials are missing, the source reports `not_configured`; if eBay denies access, it reports `blocked`. Previously saved eBay listings are retained as unverified rather than replaced with an empty result.

Official documentation: [Browse API](https://developer.ebay.com/develop/api/buy/browse), [Buy API requirements](https://developer.ebay.com/api-docs/buy/buy-requirements.html), and [OAuth credentials](https://developer.ebay.com/api-docs/static/oauth-credentials.html).

## Other marketplace sources

- Shop RSS/Atom feeds are configured in `sources.json`. Only enable feeds whose publisher permits automated access.
- Depop, Poshmark, Mercari, and Vinted remain disabled unless the required authorization is configured. Do not bypass robots rules, blocks, or access challenges.
- Last-good listings are retained when a source is disabled or unavailable and are marked unverified.
- Local sale events and some marketplace listings may be dated snapshots. Confirm current details with the original source.

## Pinterest matching

Add `PINTEREST_ACCESS_TOKEN` as a GitHub Actions repository secret to enable the read-only Pinterest board importer. It reads the configured **Outfits** board and selected sections, excluding the explicitly excluded section.

Listing photos are compared with Pinterest reference photos using CLIP. The collection workflow is configured to process up to 1,000 listing photos in its post-research matching stage; CLIP downloads and encodes those photos in smaller 64-photo chunks to limit memory use. The separate hourly Pinterest-only workflow uses the default 240-photo batch unless explicitly configured otherwise. The matcher records a photo fingerprint so work can resume in later runs. The fast preliminary style lane has its own progress counter and is displayed separately from the slower image-to-image queue. Preliminary archetype/style suggestions are not counted as qualified photo matches. A qualified match requires explicit image-to-image evidence and the additional listing-to-pin checks. Reused images are flagged for review.

Similarity is not proof of an exact product identity, authenticity, seller availability, or ownership. The website separates qualified photo matches from broader related finds and hides non-matches behind a toggle.

## Browser-only saved data

Saved finds, ratings, and manual imports are stored in the current browser. They do not automatically sync across devices or Notion embeds. Use the export/import controls in Settings to back up manual imports.

## Tests

Run the Python test suite:

```bash
python -m unittest discover -s tests -v
```

## Key files

- `index.html`: website interface and browser-side behavior.
- `map.html`: local sale map.
- `collector.py`: collection orchestration, checkpointing, and Pinterest matching.
- `marketplace_collectors.py`: bounded marketplace source routing.
- `ebay_api.py`: official eBay Browse API integration.
- `connectors.py`: shop feed and source helpers.
- `sources.json`: enabled feeds, queries, and source settings.
- `data/listings.json`: saved listing snapshot, currently committed to the public repository.
- `.github/workflows/collect.yml`: scheduled collection and publication.
- `.github/workflows/match-pinterest.yml`: scheduled Pinterest matching and publication.
- `.github/workflows/deploy-pages.yml`: GitHub Pages deployment.

## Public-data integrations

The collector may refresh public Frederick-area context from county GIS, Maryland Open Data, Library of Congress, Common Crawl, the Internet Archive, and the National Weather Service. These are best-effort public sources. Parcel/property data is presented as aggregate context, not as an individual appraisal or occupant dossier. Archive capture dates are not treated as sale dates.
