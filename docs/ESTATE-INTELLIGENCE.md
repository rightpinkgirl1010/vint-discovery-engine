# Estate Intelligence Scanner

The Estate Intelligence Scanner ranks an entire public sale event as a discovery lead. It is designed for the Attic Radar use case: find public estate, moving, yard and auction listings that may contain vintage handbags, shoes, clothing, jewelry, accessories and overlooked mixed lots even when sellers use broad or casual wording.

## Inputs

The scheduled collection workflow builds `data/estate_intelligence.json` from:

- `data/local_sales.json`
- `data/historical_sales.json`
- `data/geocoded_sales.json`

Rows are de-duplicated by their stable public event ID, URL or title. The scanner reads only public event text, source-provided photo metadata, dates, and location fields. It does not infer exact addresses, household contents, resident traits or finances.

## Score

Each sale receives a 0–100 discovery score with an evidence list:

| Signal | Maximum points | What it means |
|---|---:|---|
| Relevant inventory categories | 42 | Public description contains bag, shoe, clothing, jewelry, accessory or collectible terms. |
| Under-described item language | 20 | Vague terms such as assorted, boxes of, closet cleanout, old purses, attic or inherited items may hide useful detail. |
| Bulk/lot language | 9 | A described lot or collection may be worth inspecting as a whole. |
| Price flexibility language | 5 | Source mentions negotiable, make an offer, reduced or priced to sell. |
| Source photo coverage | 12 | Counts source-provided images; it does not claim to visually identify their contents. |
| Dated event | 6 | The source supplies an event date. |
| Public location context | 4 | The source supplies a city, ZIP, neighborhood or public address. |

Clearly irrelevant vehicle/tool-only descriptions can receive a relevance penalty. Scores are clamped to 0–100 and grouped into priority (65+), promising (40–64), watch (20–39) and low-signal (below 20).

## Confidence and limitations

- **Higher confidence** requires relevant category text, source-provided photos and a substantial description.
- **Medium confidence** means there is category evidence plus photos or enough descriptive text.
- **Low confidence** means the listing is a thin lead and needs manual verification.
- A score is not a probability, appraisal, authentication result, or guarantee that a named item is still available.
- A photo count is not visual inspection. The first release displays source-provided image URLs when available but does not invent image labels or claim computer-vision identification.
- Original source links are retained so the collector can verify current details, sale dates, address release and availability.
- A withheld address remains withheld and is never replaced with a guessed street location.

## Next scanner improvements

The next meaningful enhancement is permitted local image analysis of sale-gallery photos, with evidence attached to each photo and clear uncertainty labels. It should reuse existing Pinterest reference assets where licensing and source access permit, and must not label a brand or authenticate an item from appearance alone. Keep the existing no-ongoing-cost and provider-terms policies.
