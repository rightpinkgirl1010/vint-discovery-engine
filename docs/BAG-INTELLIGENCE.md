# Vintage Bag Intelligence

Updated: 2026-12-30

## Pinterest reference profile

The repository's current `data/pinterest_manifest.json` contains 119 local reference images across four sections. The Bags Baby section contributes 30 images. This is the actual committed manifest count; it is not a claim that thousands of Pinterest images have been imported. The Pinterest account API importer remains optional and requires an authorized `PINTEREST_ACCESS_TOKEN`.

The filenames and board references provide a more useful handbag search vocabulary than generic luxury terms:

- Chocolate, espresso, dark-brown and black leather.
- Suede, pebbled leather, croc-embossed and other tactile finishes.
- Shoulder bags, hobos, satchels, bowling/Boston bags, baguettes and east-west silhouettes.
- Front pockets, multi-zip utility details, buckles, contrast stitching and substantial hardware.
- Pierced/perforated leather, logo plaques and early-2000s proportions.

The 358 eBay search phrases include model-specific terms for Coach Soho/Ali/Legacy, Dooney Presley, Brighton Taylor Masterpiece, Etro Y2K/paisley/buckle, Dior shoulder bags, Prada satchels, Celine Boogie, Marc Jacobs Multi-Pocket, Chloé Bay, Alexander Wang Rocco and lesser-known labels found in specialist stores. They are split into 213 priority handbag queries and 145 general queries. Each hourly Browse API run reserves six of its eight query slots for handbag discovery and two for general coverage: a full priority rotation takes about 36 hours, while the general pool rotates in about 73 hours. The generated Bag Edit uses only qualified, non-reused image matches from the Bags Baby section for its Pinterest-fit signal. Daily picks prioritize researched buy bands first, then favor designer/heritage labels over accessible labels when both qualify, then use Pinterest fit. An expensive visual match does not automatically displace a more attainable bag. A similar-looking image is not proof of exact model, brand, authenticity or condition.

## Current feed audit

At the 2026-12-30 07:17 UTC inventory snapshot, 87 listings matched handbag-related title/category terms; 86 were active and image-backed. The six dedicated bag feeds had these results:

| Feed | Collector result | Interpretation |
|---|---|---|
| Quirky Finds — Vintage Leather Purses | 25 active | Working bag inventory |
| Ethel Lee Vintage — Handbags | 25 active | Working bag inventory |
| Lost Girls Vintage — Vintage Bags | 25 discovered, 0 eligible | Feed parses; current records did not pass downstream eligibility |
| The Bricolage — Preloved Purses | 24 discovered, 0 eligible | Feed parses; current records did not pass downstream eligibility |
| Metro Retro Vintage — Bags & Purses | 17 discovered, 0 eligible | Feed parses; current records did not pass downstream eligibility |
| Another Time Vintage — Handbags | Unavailable | Malformed XML; parser reported an invalid token |

The three parsed-but-ineligible feeds should not be reported as live product inventory. The collector's currency, shipping, ambiguity and eligibility rules must remain in place. Four additional specialist storefront feeds (Lucille Golden Vintage, Foundry Vintage under $400, Foundry Vintage full handbags, and FashioNica price drops) are added as trial sources; the collector checks robots.txt and reports their actual status on each run. A trial feed is not assumed to work.

## Designer research and shopping bands

These are directional buy targets, not appraisals or guaranteed market values. Sold examples are preferred; current asking prices and editorial estimates are labeled separately. Model, condition, material, hardware, authenticity evidence and completeness can change value substantially.

| Brand / model lane | Research buy target | Evidence and confidence |
|---|---:|---|
| Furla vintage leather | $40–$100 | Multiple eBay sold examples around $32.50–$161.50; medium |
| Etro paisley / leather | $75–$150 | Sold examples around $98 and $112; other models sold higher; medium |
| Celine Boogie | $180–$300 | Sold examples from roughly $194 to $480, with common lower examples near $200–$250; medium |
| YSL Muse | $225–$350 | Editorial reference near $260 and a sold example near $336; low |
| Dooney & Bourke | $30–$100 | Large sold-listing guide reports average/good/mint/deadstock examples near $29/$48/$63/$99; medium |
| Longchamp leather | $60–$130 | Current resale asks around $135–$165; asking-price evidence only; low |
| Fendi Pequin / Zucca | $125–$250 | Current under-$200 resale ask observed around $155; asking-price evidence only; low |
| Coach Soho / Ali-Legacy | $100–$200 | Sold examples around $135–$250, with special examples above $300; medium |
| Dior vintage shoulder bags | $200–$350 | Authenticated resale sold examples around $197–$485; model-specific outliers can be much higher; low-medium |
| Brighton leather | $30–$70 | Sold examples around $25–$70; a Masterpiece applique bag sold at $112; medium |
| HOBO International leather | $30–$70 | Sold examples around $29–$78; medium |
| Rosetti | $15–$35 | Ordinary shoulder bags sold around $20–$22; medium |
| B. Makowsky | $25–$60 | A brown Y2K leather hobo sold at $35; low |
| Marc Jacobs Blake / Multi-Pocket | $100–$220 | Sold examples around $157.50–$175.99, with higher special examples; medium |
| Chloé Bay | $150–$275 | Sold examples around $134–$325; medium |
| Alexander Wang Rocco | $120–$200 | Sold examples around $180 and $298; low-medium |
| Prada early-2000s bowling | $300–$450 | Sold examples around $341 and $433; a 2002 Vitello example sold at $659. Model/material differences matter; medium-low |

Unbranded listings also receive a style-based range when the title supports it: unbranded leather shoulder/hobo bags ($25–$60), croc/lizard-effect faux-leather bags ($20–$45), tapestry/floral textile bags ($25–$65), and Y2K metallic/sequin minis ($20–$45, low confidence). These ranges are intentionally broad and do not replace authentication or condition checks.

Additional under-the-radar leads are surfaced in a separate expandable shelf. The initial store-page observations (asking prices, not completed sales) include Boss Orange ($40), Courrèges ($148), Tod's ($248), Issey Miyake Pleats Please ($348), Mark Cross ($75–$225), Kooba ($109.99), Thomas Wylde ($275), BE&D ($89–$119), Gianni Chiarini ($110), Chi by Falchi ($88), Adrienne Vittadini ($48), Guess ($215), Gucci Horsebit red suede vanity ($179.99), and R&Y Augousti ($89.99), Bueno ($48), Classiques Entier ($30), Triangle New York ($25), and Miss Selfridge ($39). These are leads for further sold-comps research, not proven market values.

Store-page sources:
- Lucille Golden Vintage designer handbags: https://www.lucillegoldenvintage.com/collections/vintage-designer-handbags
- Foundry Vintage designer bags under $400: https://foundryvintage.com/collections/designer-vintage-bags-under-400
- Foundry Vintage full vintage handbag collection: https://foundryvintage.com/collections/buy-luxury-vintage-handbags
- FashioNica current price drops (high-end reference inventory; not a budget source): https://fashionica.com/collections/preowned-handbag-deals

Primary references:
- Furla sold examples: https://www.ebay.com/itm/116593286671 · https://www.ebay.com/itm/168424461872 · https://www.ebay.com/itm/800690967466 · https://www.ebay.com/itm/267801557631
- Etro sold examples: https://poshmark.com/listing/Etro-Vintage-Y2K-Brown-Coated-Leather-Paisley-Print-Large-Travel-Shoulder-Bag-6acd1d9e765ce5bc0ab24e92 · https://www.ebay.com/itm/137373383518
- Celine Boogie sold examples: https://www.ebay.com/itm/257277895290 · https://www.ebay.com/itm/336554456015 · https://us.vestiairecollective.com/women-bags/handbags/celine/black-leather-boogie-celine-handbag-52567398.shtml · https://www.austinauction.com/pastresults/lot/bidsquare-6996222
- YSL Muse: https://www.ebay.com/itm/176376697166 · https://www.purseblog.com/listicles/four-of-the-most-underrated-vintage-designer-bags/
- Coach Soho/Ali/Legacy: https://www.ebay.com/itm/306600130611 · https://www.ebay.com/itm/307194742233 · https://www.ebay.com/itm/318748978909
- Dior shoulder bags: https://www.therealreal.com/products/women/handbags/shoulder-bags/christian-dior-leather-shoulder-bag-vintage-p7foy · https://www.therealreal.com/products/women/handbags/shoulder-bags/christian-dior-leather-shoulder-bag-vintage-ozwpx
- Brighton sold examples: https://www.ebay.com/itm/285003184594 · https://www.ebay.com/itm/147589536642 · https://www.ebay.com/itm/276669182194
- HOBO International sold examples: https://www.ebay.com/itm/820144809090 · https://www.ebay.com/itm/137756847228 · https://www.ebay.com/itm/147322858537
- Rosetti and B. Makowsky sold examples: https://www.ebay.com/itm/389820805656 · https://www.ebay.com/itm/298690019640 · https://www.ebay.com/itm/297396507005
- Unbranded leather, croc and tapestry sold examples: https://www.ebay.com/itm/297849630731 · https://www.ebay.com/itm/377229862714 · https://www.ebay.com/itm/236906277061 · https://www.ebay.com/itm/116936773338 · https://www.ebay.com/itm/178001692522 · https://www.ebay.com/itm/167379303962
- Dooney: https://www.flipper-vintage.com/worth/dooney-and-bourke-bag
- Longchamp and Fendi asking-price examples: https://www.therealreal.com/sales/under-200-dollars-finds?taxons%5B%5D=493
- Prada early-2000s sold examples and editorial context: https://us.vestiairecollective.com/women-bags/handbags/prada/brown-leather-bowling-prada-handbag-63498807.shtml · https://www.elle.com/uk/fashion/trends/a63934915/vintage-bags-to-buy-now/
- Marc Jacobs Multi-Pocket sold examples: https://www.ebay.com/itm/168529464494 · https://www.ebay.com/itm/257515027027
- Chloé Bay sold examples: https://us.vestiairecollective.com/women-bags/handbags/chloe/black-leather-bay-chloe-handbag-64173215.shtml · https://www.therealreal.com/products/women/handbags/totes/chloe-bay-bag-64-65
- Alexander Wang Rocco sold examples: https://poshmark.com/listing/Alexander-Wang-Rocco-Studded-Shoulder-Bag-6ab94be4221dcb260cb90cbe · https://www.grailed.com/listings/106939682-alexander-wang-alexander-wang-rocco-studded-black-leather-bag

The research deliberately separates designer houses (Furla, Etro, Celine, YSL, Fendi, Prada) from accessible/heritage labels (Brighton, Fossil, Etienne Aigner, Tignanello, B. Makowsky, Sondra Roberts, Kenneth Cole, Liz Claiborne, Stone Mountain and Relic). These accessible labels can offer good leather, interesting hardware and useful silhouettes without being mislabeled as luxury houses.

## Price tracking and daily curation

`build_bag_intelligence.py` runs after a successful marketplace collection:

- Includes active, image-backed handbag listings only; non-USD prices are excluded.
- Adds a first observed price point, then records a new point when the price changes or at least 24 hours have passed.
- Does not infer that a missing listing sold. A listing missing from a later snapshot remains an unconfirmed absence.
- Shows observed price reductions only after two snapshots establish a lower asking price.
- Rotates a daily visual edit using the Pinterest fit, style descriptors and researched buy bands.
- Cross-references researched designer guides with matching active listings from the RSS/API inventory.

The public Bag Edit is updated with the hourly collector cadence, not a streaming real-time marketplace feed. Browser-only Bag Likes are separate from shared Saved Finds and remain local to that browser. The price history is public because the website's data files are public.

A researched buy band is a shopping guide. It is not a verified below-market score, authentication result, condition assessment or guarantee of value.
