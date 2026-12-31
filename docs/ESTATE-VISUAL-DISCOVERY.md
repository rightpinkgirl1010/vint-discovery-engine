# Estate Visual Discovery Lab

The Visual Discovery Lab has two lanes: it extracts conservative color, material, silhouette and style tags from existing marketplace listing photos, and it compares source-provided public estate-sale gallery photos with the existing Pinterest reference-image archive using Attic Radar's existing CLIP image encoder.

## Processing

- The existing Pinterest archetype pass loads the currently available reference images and writes their normalized embeddings and visual-prompt vectors to a runner-local cache. It also attaches image-derived visual tags to marketplace listing photos.
- After the research stage refreshes local, historical and geocoded sale records, the collection workflow builds the Estate Intelligence snapshot.
- The final visual pass processes up to 240 distinct public sale photos per run and compares each photo with the cached Pinterest image vectors.
- Estate photo comparisons are written to `data/estate_visual_discovery.json`; the snapshot stores public sale-photo URLs, opaque reference IDs, board labels, visual tags and similarity values. Marketplace photo tags are stored on their listing rows in `data/listings.json`. Private Pinterest image URLs, local paths, titles and embeddings are not published.
- Existing results are reused when the reference key and sale-photo URL remain unchanged.

## Marketplace visual exploration

The Marketplace Visual Explorer searches collected listing photos by CLIP-inferred colors, materials, silhouettes and style cues. It shows preliminary Pinterest archetype affinity separately from the count of qualified Pinterest matches. These tags are model suggestions, not verified facts, and do not change the existing match qualification or affordability ranking.

## How to read the results

The lab shows the top three Pinterest references for each sale photo. The score is a relative CLIP image-embedding similarity value, not a percentage probability. Whole sale-gallery photos may contain multiple objects, so the closest reference may reflect composition, color or general style rather than the same item.

The lab does not identify brands, models, materials with certainty, authenticate items, appraise them, or confirm that anything is still available. Verify the original public sale listing before acting on a lead.

## Limits and privacy

- Uses only source-provided public sale-gallery image URLs and the existing Pinterest reference archive.
- Maximum 240 sale photos are attempted per run; failed or oversized images are skipped. Only public HTTP(S) hosts are fetched; private, loopback and link-local targets are rejected, and redirects are not followed. If a source snapshot has no gallery URLs, the lab reports no comparable photos rather than crawling event pages or inventing image URLs.
- Sale images are processed in memory and are not copied into the repository. Reference embeddings are cached only in the workflow runner and are never included in the published snapshot. The existing `Pins/` directory is already part of the repository and is outside this PR's storage changes; if those files must be private, they need a separate migration to private storage.
- No household or resident profile is created, and no address is inferred.
- No new paid API or ongoing subscription is introduced.
