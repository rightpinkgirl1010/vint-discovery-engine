# Attic Radar

Live site: https://rightpinkgirl1010.github.io/vint-discovery-engine/

Attic Radar is a personal vintage-discovery dashboard. It collects public shop feeds and configured marketplace results, compares listing photos with Pinterest references, and displays publicly advertised local sales and research.

## Privacy and published data

- The GitHub repository is public. The website and its published JSON data are public too.
- **Current behavior: `data/listings.json` is committed to Git history.** The collection and Pinterest workflows write updated snapshots to `main`. Old versions can remain retrievable from Git history even after a listing disappears from the current snapshot.
- The same listing snapshot is included in the GitHub Pages deployment. Hiding an unverified listing in the interface does not make the underlying public JSON private.
- Do not put passwords, private messages, account identifiers, or private personal information in listing data, source configuration, or this repository.
- No Git-history rewrite or bulk deletion of historical snapshots is configured. Decide separately before rewriting public history because that changes existing commit references and clones.

## Collection workflow

The scheduled **collect** workflow runs hourly. It:
1. Reads the previous saved listing snapshot.
2. Collects enabled shop feeds and marketplace sources.
3. Saves a non-empty marketplace checkpoint before slower research.
4. Publishes that checkpoint, then attempts historical/public research.
5. Saves the completed snapshot and republishes the site.

A green workflow check means the workflow completed. It does **not** mean every source returned new listings. Source health on the Settings page is the source-by-source status report. A source may be `ok`, `partial`, `empty`, `off`, `blocked`, `unavailable`, or `not_configured`.

Listings retained after a source is disabled or cannot be checked are marked unverified. They are historical snapshots, not proof that the seller still has the item. Confirm price and availability on the original seller page.

## eBay: official Browse API only

eBay collection uses the official eBay Buy Browse API. The old rendered search-page collector is not used for eBay, and the project does not attempt to work around HTTP blocks or access challenges.

Add these repository secrets under **Settings → Secrets and variables → Actions → Secrets**:

- `EBAY_CLIENT_ID`: eBay Developer Program application client ID.
- `EBAY_CLIENT_SECRET`: matching application client secret.

The collector uses the application OAuth client-credentials flow and the Browse API search endpoint. **Production access is not guaranteed by having developer keys:** eBay's Buy API production requirements describe an approval/partner process for production use. If eBay requires approval for the application's access, complete that process before expecting live results. If either secret is missing, eBay reports `not_configured`; if eBay refuses the request, the source reports `blocked`. Previously saved eBay rows remain unverified. Credentials are passed only to the collection workflow and are never embedded in the website.

Official references: [Browse API search](https://developer.ebay.com/develop/api/buy/browse), [Buy API production requirements](https://developer.ebay.com/api-docs/buy/buy-requirements.html), and [OAuth credentials](https://developer.ebay.com/api-docs/static/oauth-credentials.html).

## Other marketplace sources

- Shop RSS and Atom feeds are configured in `sources.json`. Only enable feeds whose publisher permits automated access.
- Depop, Poshmark, Mercari, and Vinted remain disabled unless the required authorization is configured. Do not bypass robots rules, blocks, or challenges.
- The collector retains last-good rows when a source is disabled or unavailable, marking them unverified rather than inventing a successful refresh.
- Local sale events and public marketplace snapshots may be based on a dated source capture. Check the source page for current details.

## Pinterest photo matching

Add `PINTEREST_ACCESS_TOKEN` as a GitHub Actions repository secret to enable the read-only Pinterest board importer. The importer reads the configured Outfits board and its selected sections, excluding the explicitly excluded section.

Listing photos are compared with a stable Pinterest reference set using CLIP. Matching runs in batches of up to 240 listing photos and stores a fingerprint so the queue can resume. Similarity is evidence of visual resemblance, not proof of an exact product identity, authenticity, or seller availability. Reused photos are flagged for manual verification.

The matching workflow runs hourly between collection runs. If a run fails, inspect the **Check whether Pinterest photos remain to be matched** step and the job log. The workflow must write only `key=value` records to GitHub Actions output files; human-readable diagnostics belong in the normal log stream.

## Local browser data

Saved finds, ratings, and manual imports are stored in the current browser. They do not automatically sync across devices or Notion embeds. Use the export/import controls in Settings to back up manual imports.

## Project checks

Run the test suite with:

```bash
python -m unittest discover -s tests -v
```

The collection and deployment workflows run tests before publishing where configured.

## Repository map

- `index.html`: website interface and browser-side behavior.
- `map.html`: local sale map.
- `collector.py`: collection orchestration, checkpointing, and Pinterest matching.
- `marketplace_collectors.py`: bounded marketplace source routing.
- `ebay_api.py`: official eBay Browse API integration.
- `connectors.py`: shop feed and source helpers.
- `sources.json`: enabled feeds, queries, and source settings.
- `data/listings.json`: saved listing snapshot, currently committed to the public repository.
- `.github/workflows/collect.yml`: scheduled collection and publication.
- `.github/workflows/match-pinterest.yml`: scheduled Pinterest matching.
- `.github/workflows/deploy-pages.yml`: Pages deployment after matching or relevant changes.

## Public-data integrations

The collector may refresh public Frederick-area context from county GIS, Maryland Open Data, Library of Congress, Common Crawl, the Internet Archive, and the National Weather Service. These are best-effort public sources. Parcel and property information is presented as aggregate context, not as an individual appraisal or an occupant dossier. Historical archive capture dates are not treated as sale dates.
