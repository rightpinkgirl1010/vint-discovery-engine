# Estate Visual Discovery Lab

The Visual Discovery Lab compares source-provided public estate-sale gallery photos with the existing Pinterest reference-image archive using the same CLIP image encoder used by Attic Radar's visual workflow.

## Processing

- The existing Pinterest archetype pass loads the currently available reference images and writes their normalized embeddings to a runner-local cache.
- After the research stage refreshes local, historical and geocoded sale records, the collection workflow builds the Estate Intelligence snapshot.
- The final visual pass processes up to 240 distinct public sale photos per run and compares each photo with the cached Pinterest image vectors.
- The output is written to `data/estate_visual_discovery.json`; it stores public sale-photo URLs, opaque reference IDs, board labels and similarity values. Private Pinterest image URLs, local paths, titles and embeddings are not published.
- Existing results are reused when the reference key and sale-photo URL remain unchanged.

## How to read the results

The lab shows the top three Pinterest references for each sale photo. The score is a relative CLIP image-embedding similarity value, not a percentage probability. Whole sale-gallery photos may contain multiple objects, so the closest reference may reflect composition, color or general style rather than the same item.

The lab does not identify brands, models, materials with certainty, authenticate items, appraise them, or confirm that anything is still available. Verify the original public sale listing before acting on a lead.

## Limits and privacy

- Uses only source-provided public sale-gallery image URLs and the existing Pinterest reference archive.
- Maximum 240 sale photos are attempted per run; failed or oversized images are skipped. If a source snapshot has no gallery URLs, the lab reports no comparable photos rather than crawling event pages or inventing image URLs.
- Sale images are processed in memory and are not copied into the repository. Pinterest reference images and local paths remain in the runner-local cache and are never included in the published snapshot.
- No household or resident profile is created, and no address is inferred.
- No new paid API or ongoing subscription is introduced.
