# Reverse Pinterest Visual Search

Each card in the Pinterest reference gallery now has a **Find listings like this** action. It opens Board Matches filtered to collected listings whose `pinMatches` contain that exact reference image.

## Match rules

- Only `qualified_visual_match === true` entries are included.
- Reused seller/reference photos are excluded.
- Results are sorted by the existing qualified similarity score, with the existing deal rank used as a tie-breaker.
- The filter can be cleared without changing the user's saved inventory or persistent board settings.
- Existing board filters clear the one-off reference filter when selected.

## What this is — and is not

This is reverse navigation over already-computed Pinterest image-to-image matches. It does not run a new reverse-image search against external marketplaces, upload reference photos to a third party, or infer new matches in the browser. If a reference has no qualified collected matches, the existing empty state explains that there are no matching listings yet.

The feature does not change the match threshold, affordability formula, authenticity evidence, listing status, or collector sources. Similarity is not proof of exact item identity or authenticity.
