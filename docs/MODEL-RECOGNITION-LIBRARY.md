# Model Recognition Library

The library is a curated reference catalog for vintage and heritage handbag and footwear model families. It currently includes 32 entries across Coach, Dooney & Bourke, Dior, Fendi, Gucci, Prada, Balenciaga, Chanel, Louis Vuitton, Etro, Ferragamo, Dr. Martens, New Rock, Miu Miu, Tory Burch and Jeffrey Campbell.

## Recognition method

The first release recognizes a model only when a listing title or description contains an explicit catalog alias. Title evidence is ranked above description evidence. The confidence field is a lexical evidence-strength label, not a probability. Generic words such as "saddle", "city", "sohoish" or "leather purse" are not sufficient by themselves.

The collector writes `data/model_recognition.json` from the current listing snapshot. The map's Model Recognition Library lets visitors search the curated catalog, filter bags/shoes, and inspect collected listings with explicit model-name evidence.

## Limits

- This is not image-based exact-model recognition. CLIP resemblance, color/material tags and Pinterest matches are not used to assert a brand or model.
- A seller can mislabel an item. A text match is a lead to verify against construction details, hardware, labels, serial/date codes and trusted references; it is not authentication or appraisal.
- Unrecognized listings remain in the normal inventory. The catalog never changes affordability scores, Pinterest qualification thresholds, listing ranking or active status.
- No paid API, new secret, external scraping or recurring service is introduced.

## Extending the catalog

Add a stable ID, category (`bag` or `shoe`), brand, model family, approximate era, explicit aliases and conservative distinguishing notes to `data/model_recognition_library.json`. Add regression tests for both positive and negative alias cases. Prefer full brand-plus-model aliases over generic model words to reduce false positives.
