"""Build the Pinterest-led handbag discovery feed and append observed price history.

This is an asking-price tracker, not a sold-comps valuation engine. It only records
prices from active, image-backed listings already present in the permitted inventory.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import re
from typing import Any

BAG_WORDS = re.compile(
    r"\b(?:handbags?|purses?|pocketbooks?|bags?|satchels?|hobos?|totes?|"
    r"clutches?|crossbodies?|shoulder bags?|bowling bags?|boston bags?|"
    r"baguettes?)\b", re.I
)
NON_BAG_CONTEXT = re.compile(r"\b(?:baggy jeans|baggy pants|baggy shorts|baggy trousers)\b", re.I)
BRANDS = [
    (r"\byves saint laurent\b|\bsaint laurent\b|\bysl\b", "Yves Saint Laurent"),
    (r"\bc[eé]line\b", "Celine"),
    (r"\bdooney\s*(?:&|and)?\s*bourke\b", "Dooney & Bourke"),
    (r"\bb\.?\s*makowsky\b", "B. Makowsky"),
    (r"\betienne\s+aigner\b", "Etienne Aigner"),
    (r"\bbrighton\b", "Brighton"),
    (r"\blongchamp\b", "Longchamp"),
    (r"\bfurla\b", "Furla"),
    (r"\betro\b", "Etro"),
    (r"\bchlo[eé]\b", "Chloe"),
    (r"\bfendi\b", "Fendi"),
    (r"\bprada\b", "Prada"),
    (r"\bdior\b", "Dior"),
    (r"\bhobo\s+international\b", "HOBO International"),
    (r"\bros[eé]tti\b", "Rosetti"),
    (r"\bboss\s+orange\b", "Boss Orange"),
    (r"\bcourr[eè]ges\b|\bcourreges\b", "Courreges"),
    (r"\btod[’']?s\b", "Tod's"),
    (r"\bissey\s+miyake\b", "Issey Miyake"),
    (r"\bmark\s+cross\b", "Mark Cross"),
    (r"\bkooba\b", "Kooba"),
    (r"\bthomas\s+wylde\b", "Thomas Wylde"),
    (r"\bbe\s*&\s*d\b|\bbe\s+and\s+d\b", "BE&D"),
    (r"\bgianni\s+chiarini\b", "Gianni Chiarini"),
    (r"\bchi\s+by\s+falchi\b", "Chi by Falchi"),
    (r"\badrienne\s+vittadini\b", "Adrienne Vittadini"),
    (r"\bbuen[oó]\b", "Bueno"),
    (r"\bclassiques\s+entier\b", "Classiques Entier"),
    (r"\btriangle\s+new\s+york\b", "Triangle New York"),
    (r"\bmiss\s+selfridge\b", "Miss Selfridge"),
    (r"\bfrancesco\s+biasia\b", "Francesco Biasia"),
    (r"\bmandarina\s*duck\b", "Mandarina Duck"),
    (r"\blancel\b", "Lancel"),
    (r"\bcoccinelle\b", "Coccinelle"),
    (r"\bbotkier\b", "Botkier"),
    (r"\btreesje\b", "Treesje"),
    (r"\blinea\s+pelle\b", "Linea Pelle"),
    (r"\bradley\s+london\b", "Radley London"),
    (r"\ble\s+tanneur\b", "Le Tanneur"),
    (r"\btignanello\b", "Tignanello"),
    (r"\belliott?\s+lucca\b", "Elliott Lucca"),
    (r"\bhayden\s+harnett\b", "Hayden Harnett"),
    (r"\bbaby\s+phat\b", "Baby Phat"),
    (r"\bfoley\s*\+\s*corinna\b|\bfoley\s+and\s+corinna\b", "Foley + Corinna"),
    (r"\bl\.?a\.?m\.?b\.?\b|\blamb\b", "L.A.M.B."),
    (r"\bpatricia\s+nash\b", "Patricia Nash"),
    (r"\bgryson\b", "Gryson"),
    (r"\bgucci\b", "Gucci"),
    (r"\br\s*&\s*y\s+augousti\b", "R&Y Augousti"),
    (r"\bcoach\b", "Coach"),
    (r"\bfossil\b", "Fossil"),
    (r"\btignanello\b", "Tignanello"),
    (r"\bsondra\s+roberts\b", "Sondra Roberts"),
    (r"\bkenneth\s+cole\b", "Kenneth Cole"),
    (r"\bliz\s+claiborne\b", "Liz Claiborne"),
    (r"\bstone\s+mountain\b", "Stone Mountain"),
    (r"\brelic\b", "Relic"),
    (r"\bguess\b", "Guess"),
    (r"\balexander\s+wang\b", "Alexander Wang"),
    (r"\bmarc\s+jacobs\b", "Marc Jacobs"),
    (r"\bbrahmin\b", "Brahmin"),
    (r"\bbally\b", "Bally"),
    (r"\blancel\b", "Lancel"),
    (r"\blo[eö]we\b", "Loewe"),
]
STYLE_PATTERNS = [
    ("chocolate / espresso", r"\b(?:chocolate|espresso|dark brown|brown|cognac|mahogany)\b"),
    ("black", r"\bblack\b"),
    ("red / burgundy", r"\b(?:red|burgundy|oxblood|wine)\b"),
    ("leather", r"\bleather\b"),
    ("suede", r"\bsuede\b"),
    ("pebbled texture", r"\b(?:pebbled|pebble grain)\b"),
    ("croc / embossed texture", r"\b(?:croc|crocodile|alligator|embossed|lizard grain)\b"),
    ("paisley / patterned", r"\b(?:paisley|patterned|print)\b"),
    ("hobo / slouchy", r"\b(?:hobo|slouchy|slouch)\b"),
    ("shoulder / baguette", r"\b(?:shoulder|baguette|east.?west)\b"),
    ("satchel / bowling", r"\b(?:satchel|bowling|boston)\b"),
    ("crossbody", r"\bcrossbody\b"),
    ("front pockets / utility", r"\b(?:front pocket|multi.?pocket|utility|multi.?zip|zip pocket)\b"),
    ("hardware / buckle detail", r"\b(?:hardware|buckle|turnlock|ring clasp|logo plaque)\b"),
    ("pierced / perforated", r"\b(?:pierced|perforated|cut.?out)\b"),
    ("Y2K / early 2000s", r"\b(?:y2k|2000s|early 2000s|aughts)\b"),
    ("90s", r"\b(?:1990s|90s)\b"),
]


def read_json(path: pathlib.Path, fallback: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return fallback


def write_json(path: pathlib.Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    temp.replace(path)


def as_price(row: dict) -> tuple[float | None, str | None]:
    raw = row.get("price")
    currency = str(row.get("price_currency") or row.get("currency") or "").upper() or None
    try:
        price = float(str(raw).replace(",", "").replace("$", "").strip())
    except (TypeError, ValueError):
        return None, currency
    if price < 0 or currency != "USD":
        return None, currency
    return round(price, 2), currency


def is_bag_listing(row: dict) -> bool:
    category = str(row.get("category") or "").casefold()
    title = str(row.get("title") or "")
    if category in {"shoe", "shoes", "clothing", "jewelry"}:
        return False
    if NON_BAG_CONTEXT.search(title):
        return False
    return category in {"bag", "bags", "handbag", "handbags", "purse", "purses"} or bool(BAG_WORDS.search(title))


def identify_brand(title: str) -> str | None:
    for pattern, brand in BRANDS:
        if re.search(pattern, title, re.I):
            return brand
    return None


def style_tags(row: dict, matches: list[dict]) -> list[str]:
    text = " ".join([
        str(row.get("title") or ""),
        str(row.get("description") or ""),
        " ".join(str(m.get("title") or "") for m in matches),
    ])
    return [label for label, pattern in STYLE_PATTERNS if re.search(pattern, text, re.I)]


def qualified_bag_matches(row: dict) -> list[dict]:
    matches = []
    for match in row.get("pinMatches") or []:
        if not isinstance(match, dict):
            continue
        if match.get("qualified_visual_match") is not True:
            continue
        if match.get("image_reuse_warning") is True:
            continue
        board = str(match.get("section") or match.get("board") or "").casefold()
        if "bags baby" not in board and "bags-baby" not in board:
            continue
        matches.append(match)
    return sorted(matches, key=lambda m: float(m.get("sim") or m.get("similarity") or 0), reverse=True)


def guide_for(brand: str | None, guides: list[dict]) -> dict | None:
    if not brand:
        return None
    return next((g for g in guides if str(g.get("brand", "")).casefold() == brand.casefold()), None)


def style_guide_for(row: dict, guides: list[dict]) -> dict | None:
    title = str(row.get("title") or "")
    material = str(row.get("material") or "")
    text = title + " " + material
    guide_id = None
    if re.search(r"\b(?:tapestry|needlepoint|carpet bag|floral textile)\b", text, re.I):
        guide_id = "tapestry"
    elif re.search(r"\b(?:croc|crocodile|lizard|alligator)\b", text, re.I):
        guide_id = "unbranded_croc"
    elif re.search(r"\b(?:metallic|sequin)\b", text, re.I):
        guide_id = "y2k_metallic"
    elif re.search(r"\bleather\b", text, re.I) and re.search(
        r"\b(?:shoulder|hobo|satchel|tote|crossbody|bag|purse)\b", text, re.I
    ):
        guide_id = "unbranded_leather"
    elif re.search(r"\b(?:hobo|shoulder bag)\b", text, re.I):
        guide_id = "unbranded_hobo"
    if not guide_id:
        return None
    return next((g for g in guides if g.get("id") == guide_id), None)


def source_rows_for_bags(source_statuses: list[dict]) -> list[dict]:
    keywords = ("bag", "handbag", "purse")
    return [
        {
            "name": row.get("name"),
            "status": row.get("status"),
            "count": row.get("count", 0),
            "active_count": row.get("active_count", row.get("count", 0)),
            "message": row.get("message"),
            "checked": row.get("checked"),
            "last_success": row.get("last_success"),
        }
        for row in source_statuses
        if (
            any(k in str(row.get("name") or "").casefold() for k in keywords)
            or str(row.get("name") or "").strip().casefold() == "ebay"
        )
    ]


def pinterest_style_context(manifest: dict, archetypes: list[dict]) -> tuple[list[dict], dict, list[str]]:
    """Use all Pinterest boards as style context, not just the handbag board."""
    items = [item for item in manifest.get("items") or [] if isinstance(item, dict)]
    style_items = [
        item for item in items
        if str(item.get("category") or "").casefold() not in {"bags baby", "bags-baby"}
        and (item.get("file") or item.get("image_url"))
    ]
    category_counts = {}
    for item in style_items:
        category = str(item.get("category") or "Pinterest")
        category_counts[category] = category_counts.get(category, 0) + 1

    quotas = {"Outfits": 10, "On Top": 3, "Bottom Bitches": 2, "Twinkle Toes": 2, "WrightCountryQue": 1}
    selected = []
    for category, quota in quotas.items():
        candidates = [item for item in style_items if str(item.get("category") or "").casefold() == category.casefold()]
        candidates.sort(key=lambda item: (
            0 if item.get("source") == "pinterest-rss" else 1,
            str(item.get("file") or item.get("id") or ""),
        ))
        if not candidates:
            continue
        # Sample across the board rather than showing only the first files in a sorted folder.
        step = max(1, len(candidates) // quota)
        selected.extend(candidates[index] for index in range(0, len(candidates), step)[:quota])
    if len(selected) < 12:
        used = {str(item.get("id") or item.get("pin_id") or item.get("file")) for item in selected}
        remainder = [item for item in style_items
                     if str(item.get("id") or item.get("pin_id") or item.get("file")) not in used]
        remainder.sort(key=lambda item: str(item.get("file") or item.get("id") or ""))
        selected.extend(remainder[:12 - len(selected)])

    style_references = []
    for item in selected[:18]:
        file = str(item.get("file") or "")
        title = str(item.get("title") or item.get("filename") or "")
        if title and re.fullmatch(r"pinterest_(?:e1_)?[A-Za-z0-9_-]{8,}", pathlib.PurePosixPath(title).stem, re.I):
            title = ""
        if not title and file:
            stem = pathlib.PurePosixPath(file).stem
            title = "" if re.fullmatch(r"pinterest_(?:e1_)?[A-Za-z0-9_-]{8,}", stem, re.I) else re.sub(r"[-_]+", " ", stem)
        style_references.append({
            "id": item.get("id") or item.get("pin_id") or file or item.get("image_url"),
            "category": item.get("category") or "Pinterest style",
            "file": file or None,
            "image_url": item.get("image_url"),
            "url": item.get("url"),
            "title": title or str(item.get("category") or "Pinterest style reference"),
            "source": item.get("source") or "pinterest-local",
        })

    dynamic_terms = []
    for archetype in archetypes:
        vibe = str(archetype.get("vibe") or "").casefold()
        if vibe and vibe not in {"classic", "visual style", "fashion"}:
            term = f"vintage {vibe} leather shoulder bag"
            if term not in dynamic_terms:
                dynamic_terms.append(term)
        colors = [str(value).casefold() for value in archetype.get("colors") or []]
        materials = [str(value).casefold() for value in archetype.get("materials") or []]
        silhouettes = [str(value).casefold() for value in archetype.get("silhouettes") or []]
        details = [str(value).casefold() for value in archetype.get("details") or []]
        bag_shapes = [str(value).casefold() for value in archetype.get("bag_shapes") or []]
        styles = [str(value).casefold() for value in archetype.get("styles") or []]
        color = next((value for value in colors if value in {
            "black", "chocolate brown", "brown", "burgundy", "wine", "oxblood",
            "tan", "camel", "cream", "ivory", "olive", "red", "charcoal",
        }), "")
        material = next((value for value in materials if value in {
            "leather", "suede", "velvet", "denim", "nylon", "canvas", "tapestry",
        }), "leather")
        silhouette = next((value for value in silhouettes if value in {"slouchy", "oversized", "relaxed", "baggy"}), "")
        detail = next((value for value in details if value in {
            "buckle", "chain hardware", "contrast stitching", "multi-pocket",
            "d-ring", "grommet", "zipper", "patchwork", "embroidery", "fringe", "studs",
        }), "")
        if color:
            term = f"vintage {color} {material} shoulder bag"
            if term not in dynamic_terms:
                dynamic_terms.append(term)
        if silhouette:
            term = f"vintage {silhouette} {material} hobo bag"
            if term not in dynamic_terms:
                dynamic_terms.append(term)
        if detail:
            term = f"vintage {detail} {material} handbag"
            if term not in dynamic_terms:
                dynamic_terms.append(term)
        bag_shape = next((value for value in bag_shapes if value in {
            "east-west", "hobo", "crescent", "bowling", "bucket", "saddle",
            "messenger", "tote", "top-handle", "doctor", "mini shoulder", "satchel", "flap",
        }), "")
        if bag_shape:
            term = f"vintage {bag_shape} {material} handbag"
            if term not in dynamic_terms:
                dynamic_terms.append(term)
        if "y2k" in styles or "y2k" in vibe:
            term = f"Y2K {detail or material} shoulder bag"
            if term not in dynamic_terms:
                dynamic_terms.append(term)
        if len(dynamic_terms) >= 24:
            break

    profile = {
        "style_reference_count": len(style_items),
        "style_reference_categories": category_counts,
        "style_archetypes": [
            {key: item.get(key) for key in (
                "id", "section", "label", "vibe", "descriptor", "reference_count",
                "colors", "materials", "silhouettes", "details", "bag_shapes", "styles",
            )}
            for item in archetypes[:24]
        ],
        "dynamic_search_terms": dynamic_terms[:24],
    }
    return style_references, profile, dynamic_terms[:24]



SHOE_WORDS = re.compile(
    r"\b(?:shoes?|boots?|booties?|heels?|sneakers?|loafers?|sandals?|mules?|pumps?|"
    r"mary\s*janes?|slingbacks?|oxfords?|clogs?|wedges?|creepers?|platforms?)\b", re.I
)
SHOE_SMALL_SIZE = re.compile(r"\b(?:size|sz|us|women'?s?)\s*(?:[5-9]|10)(?:\.5)?\b|\(\s*(?:[5-9]|10)(?:\.5)?(?:\s*[–-]\s*(?:[5-9]|10)(?:\.5)?)?\s*\)", re.I)
SHOE_SIZE_11_12 = re.compile(
    r"\b(?:size|sz|us|women'?s?)\s*(?:11|12)(?:\.5)?\b|"
    r"\b(?:11|12)(?:\.5)?\s*(?:w|ww|wide)\b|\bwide[\s-]+(?:width|fit)\b", re.I
)


def shoe_size_status(row: dict) -> str:
    text = " ".join(str(row.get(key) or "") for key in ("title", "description", "size", "size_label"))
    if SHOE_SMALL_SIZE.search(text):
        return "excluded_smaller_size"
    return "size_11_12_or_wide" if SHOE_SIZE_11_12.search(text) else "size_not_stated"


def identify_shoe_brand(text: str, guides: list[dict]) -> dict | None:
    normalized = str(text or "").casefold()
    for guide in sorted(guides, key=lambda item: len(str(item.get("name") or "")), reverse=True):
        name = str(guide.get("name") or "").strip()
        if name and re.search(r"(?<!\w)" + re.escape(name.casefold()) + r"(?!\w)", normalized):
            return guide
    return None


def build_shoe_payload(
    listings_payload: dict,
    manifest: dict,
    shoe_guide: dict,
    history: dict,
    now: dt.datetime | None = None,
) -> tuple[dict, dict]:
    now = (now or dt.datetime.now(dt.timezone.utc)).astimezone(dt.timezone.utc).replace(microsecond=0)
    stamp = now.isoformat().replace("+00:00", "Z")
    day = now.date()
    guides = shoe_guide.get("brands") or []
    shop_all = listings_payload.get("shop_all") if isinstance(listings_payload.get("shop_all"), dict) else {}
    archetypes = [
        item for item in (shop_all.get("pinterest_archetypes") or [])
        if isinstance(item, dict) and re.search(r"twinkle|shoe", str(item.get("section") or ""), re.I)
    ]
    dynamic_terms = []
    for archetype in archetypes:
        colors = [str(value).casefold() for value in archetype.get("colors") or []]
        materials = [str(value).casefold() for value in archetype.get("materials") or []]
        silhouettes = [str(value).casefold() for value in archetype.get("silhouettes") or []]
        details = [str(value).casefold() for value in archetype.get("details") or []]
        styles = [str(value).casefold() for value in archetype.get("styles") or []]
        color = next((value for value in colors if value in {"black", "brown", "chocolate brown", "burgundy", "oxblood", "cream", "tan", "red", "olive"}), "")
        material = next((value for value in materials if value in {"leather", "suede", "denim", "velvet", "satin", "nylon"}), "leather")
        silhouette = next((value for value in silhouettes if value in {"platform", "chunky", "slouchy", "pointed", "knee-high", "tall", "mary jane"}), "")
        detail = next((value for value in details if value in {"buckle", "studs", "grommet", "lace-up", "chain hardware", "contrast stitching"}), "")
        if color:
            dynamic_terms.append(f"vintage {color} {material} boots women's size 11")
        if silhouette:
            dynamic_terms.append(f"Y2K {silhouette} {material} shoes size 11")
        if detail:
            dynamic_terms.append(f"vintage {detail} {material} shoes size 11")
        if "y2k" in styles:
            dynamic_terms.append(f"Y2K {material} platform boots women's size 11")
        if len(dynamic_terms) >= 24:
            break
    dynamic_terms = list(dict.fromkeys(dynamic_terms))[:24]
    old_items = history.get("items") if isinstance(history.get("items"), dict) else {}
    updated_history = dict(old_items)
    current = []

    for row in listings_payload.get("listings") or []:
        if not isinstance(row, dict) or row.get("active") is False:
            continue
        if row.get("availability_status") in {"unverified", "removed", "sold", "ended"}:
            continue
        text = " ".join(str(row.get(key) or "") for key in ("title", "description", "category", "item_type"))
        if not SHOE_WORDS.search(text) or shoe_size_status(row) == "excluded_smaller_size":
            continue
        image, url = row.get("image") or row.get("image_url"), row.get("url")
        if not image or not url or not str(image).startswith(("http://", "https://")):
            continue
        amount, currency = as_price(row)
        if amount is None or currency != "USD":
            continue

        item_id = str(row.get("id") or url)
        guide = identify_shoe_brand(text, guides)
        trail = list(updated_history.get(item_id) or [])
        previous = trail[-1] if trail else None
        try:
            previous_price = float(previous.get("price")) if previous else None
        except (TypeError, ValueError):
            previous_price = None
        last_at = None
        if previous:
            try:
                last_at = dt.datetime.fromisoformat(str(previous.get("observed_at")).replace("Z", "+00:00"))
            except (TypeError, ValueError):
                last_at = None
        due = previous is None or last_at is None or (now - last_at.astimezone(dt.timezone.utc)) >= dt.timedelta(hours=24)
        changed = previous is None or previous_price is None or round(previous_price, 2) != amount
        if changed or due:
            trail.append({"observed_at": stamp, "price": amount, "currency": currency})
        trail = trail[-180:]
        updated_history[item_id] = trail

        drop = None
        if len(trail) >= 2:
            try:
                old_price = float(trail[-2]["price"])
                if old_price > 0 and amount < old_price:
                    drop = round((old_price - amount) / old_price * 100, 1)
            except (KeyError, TypeError, ValueError):
                pass
        target = [float(guide["low"]), float(guide["high"])] if guide else None
        position = "not_scored"
        if target:
            position = "below_researched_buy_band" if amount < target[0] else (
                "within_researched_buy_band" if amount <= target[1] else "above_researched_buy_band"
            )
        size_status = shoe_size_status(row)
        pin_matches = row.get("pinMatches") if isinstance(row.get("pinMatches"), list) else []
        qualified = [match for match in pin_matches if isinstance(match, dict)
                     and match.get("qualified_visual_match") is True
                     and not match.get("image_reuse_warning")
                     and re.search(r"twinkle|shoe", str(match.get("section") or ""), re.I)]
        archetypes = row.get("pinArchetypeMatches") if isinstance(row.get("pinArchetypeMatches"), list) else []
        def score_value(value: Any) -> float:
            try:
                return float(value or 0)
            except (TypeError, ValueError):
                return 0.0
        archetype_score = max([score_value(match.get("affinity")) for match in archetypes
                               if isinstance(match, dict) and re.search(r"twinkle|shoe", str(match.get("section") or ""), re.I)] or [0])
        pinterest_score = round(max([score_value(match.get("sim") or match.get("similarity")) for match in qualified] or [archetype_score]), 3)
        tags = []
        for label, pattern in (
            ("Y2K", r"y2k|2000s|00s"), ("Platform", r"platform|chunky|stacked"),
            ("Goth / alt", r"goth|gothic|punk|grunge|emo|stud|rivet"),
            ("Moto", r"moto|biker|harness|motorcycle"), ("Western", r"cowboy|western|cowgirl"),
            ("Leather", r"leather"), ("Suede", r"suede"), ("Mary Jane", r"mary\s*janes?"),
        ):
            if re.search(pattern, text, re.I):
                tags.append(label)
        current.append({
            "id": item_id, "title": str(row.get("title") or "Untitled shoe listing"),
            "description": str(row.get("description") or ""), "brand": guide.get("name") if guide else None,
            "brand_tier": guide.get("tier") if guide else None,
            "brand_priority": 2 if guide and "designer" in str(guide.get("tier") or "").casefold()
                else 1 if guide else 0,
            "price": amount, "currency": currency, "image": image, "url": url,
            "source": row.get("source") or row.get("platform") or "Unknown source",
            "condition": row.get("condition") or None, "listed": row.get("listed") or None,
            "checked": row.get("checked") or listings_payload.get("updated") or stamp,
            "size_status": size_status, "style_tags": tags, "pinterest_fit_score": pinterest_score or None,
            "pinterest_match_count": len(qualified), "price_target_usd": target,
            "price_position": position, "price_drop_percent": drop, "price_history": trail,
        })

    deduped = {}
    for item in current:
        key = str(item["url"]).split("#", 1)[0].rstrip("/").casefold()
        if key not in deduped or (item.get("pinterest_fit_score") or 0) > (deduped[key].get("pinterest_fit_score") or 0):
            deduped[key] = item
    current = list(deduped.values())

    def rank(item: dict) -> tuple:
        return (
            1 if item.get("size_status") == "size_11_12_or_wide" else 0,
            int(item.get("brand_priority") or 0),
            1 if item.get("price_position") in {"below_researched_buy_band", "within_researched_buy_band"} else 0,
            item.get("pinterest_fit_score") or 0,
            len(item.get("style_tags") or []),
        )

    ranked = sorted(current, key=rank, reverse=True)
    pool = ranked[:min(36, len(ranked))]
    offset = (day.timetuple().tm_yday * 5) % len(pool) if pool else 0
    rotated = pool[offset:] + pool[:offset] if pool else []
    daily = rotated[:12]
    price_drops = sorted(
        [item for item in current if item.get("price_drop_percent") is not None],
        key=lambda item: (item.get("price_drop_percent") or 0, rank(item)), reverse=True
    )[:16]

    references = []
    for ref in manifest.get("items") or []:
        if str(ref.get("category") or "").casefold() != "twinkle toes":
            continue
        file = str(ref.get("file") or "")
        references.append({
            "id": ref.get("id"), "board": "Twinkle Toes", "file": file,
            "title": re.sub(r"[-_]+", " ", pathlib.PurePosixPath(file).stem).strip(),
            "source": ref.get("source") or "pinterest-local",
        })

    guide_rows = []
    for guide in guides:
        row = dict(guide)
        matches = [item for item in ranked if str(item.get("brand") or "").casefold() == str(guide.get("name") or "").casefold()]
        row["active_listing_count"] = len(matches)
        row["current_listings"] = [
            {key: item.get(key) for key in ("id", "title", "price", "image", "url", "source", "checked", "size_status")}
            for item in matches[:4]
        ]
        guide_rows.append(row)

    payload = {
        "schema_version": 1, "updated": stamp, "currency": "USD",
        "summary": {
            "active_shoe_listings": len(current),
            "size_11_12_or_wide_count": sum(1 for item in current if item["size_status"] == "size_11_12_or_wide"),
            "daily_edit_count": len(daily), "price_drop_count": len(price_drops),
            "pinterest_shoe_references": len(references),
            "price_history_items": sum(1 for trail in updated_history.values() if trail),
        },
        "pinterest_references": references, "featured_today": daily[0] if daily else None,
        "daily_picks": daily, "price_drops": price_drops,
        "tracked_listings": sorted(current, key=rank, reverse=True),
        "price_guides": guide_rows, "search_terms": list(dict.fromkeys(dynamic_terms + (shoe_guide.get("search_terms") or [])))[:48],
        "pinterest_style_profile": {"archetypes": archetypes[:24], "dynamic_search_terms": dynamic_terms},
        "price_method_note": shoe_guide.get("method_note") or (
            "Good-buy targets are directional estimates, not appraisals. Verify exact size, width, condition and sold comparables."
        ),
    }
    return payload, {"schema_version": 1, "updated": stamp, "items": updated_history}


def build_payload(
    listings_payload: dict,
    manifest: dict,
    research: dict,
    history: dict,
    now: dt.datetime | None = None,
) -> tuple[dict, dict]:
    now = now or dt.datetime.now(dt.timezone.utc)
    now = now.astimezone(dt.timezone.utc).replace(microsecond=0)
    stamp = now.isoformat().replace("+00:00", "Z")
    day = now.date()
    shop_all = listings_payload.get("shop_all") if isinstance(listings_payload.get("shop_all"), dict) else {}
    pinterest_archetypes = shop_all.get("pinterest_archetypes") or []
    style_references, style_profile, dynamic_style_terms = pinterest_style_context(manifest, pinterest_archetypes)
    guides = research.get("price_guides") or []
    lookup_guides = guides + (research.get("discovery_labels") or [])
    old_items = history.get("items") if isinstance(history.get("items"), dict) else {}
    updated_history = dict(old_items)
    current = []

    for row in listings_payload.get("listings") or []:
        if not isinstance(row, dict) or row.get("active") is False:
            continue
        if row.get("availability_status") in {"unverified", "removed", "sold", "ended"}:
            continue
        if not is_bag_listing(row):
            continue
        image = row.get("image") or row.get("image_url")
        url = row.get("url")
        if not image or not url or not str(image).startswith(("http://", "https://")):
            continue
        price, currency = as_price(row)
        if price is None or currency != "USD":
            continue
        brand_from_title = identify_brand(str(row.get("title") or ""))
        brand = brand_from_title or identify_brand(str(row.get("description") or ""))
        matches = qualified_bag_matches(row)
        top_match = matches[0] if matches else None
        tags = style_tags(row, matches)
        guide = guide_for(brand, lookup_guides)
        style_guide = style_guide_for(row, research.get("style_price_guides") or []) if not guide else None
        price_guide = guide or style_guide
        target = price_guide.get("target_buy_usd") if price_guide else None
        price_position = "not_scored"
        if price is not None and isinstance(target, list) and len(target) == 2:
            if price < float(target[0]):
                price_position = "below_researched_buy_band"
            elif price <= float(target[1]):
                price_position = "within_researched_buy_band"
            else:
                price_position = "above_researched_buy_band"

        item_id = str(row.get("id") or url)
        trail = list(updated_history.get(item_id) or [])
        if price is not None:
            previous = trail[-1] if trail else None
            previous_price = previous.get("price") if previous else None
            try:
                changed = previous is None or round(float(previous_price), 2) != price
            except (TypeError, ValueError):
                changed = True
            last_at = None
            if previous:
                try:
                    last_at = dt.datetime.fromisoformat(str(previous.get("observed_at")).replace("Z", "+00:00"))
                except (TypeError, ValueError):
                    last_at = None
            due = previous is None or last_at is None or (now - last_at.astimezone(dt.timezone.utc)) >= dt.timedelta(hours=24)
            if changed or due:
                trail.append({"observed_at": stamp, "price": price, "currency": currency or "USD"})
            trail = trail[-180:]
            updated_history[item_id] = trail

        price_drop = None
        if len(trail) >= 2:
            try:
                old_price = float(trail[-2]["price"])
                if old_price > 0 and price is not None and price < old_price:
                    price_drop = round((old_price - price) / old_price * 100, 1)
            except (KeyError, TypeError, ValueError):
                pass

        board_match = bool(top_match)
        style_score = round(
            min(100, (min(5, len(tags)) * 8) + (min(3, len(matches)) * 8) + (25 if board_match else 0)),
            1,
        )
        current.append({
            "id": item_id,
            "title": str(row.get("title") or "Untitled handbag"),
            "description": str(row.get("description") or ""),
            "brand": brand,
            "brand_evidence": "title" if brand_from_title else "description" if brand else None,
            "brand_tier": guide.get("tier") if guide else None,
            "brand_priority": 2 if guide and guide.get("priority_class") == "designer" else 1 if guide else 0,
            "price_guide_label": guide.get("brand") if guide else style_guide.get("label") if style_guide else None,
            "price_guide_confidence": price_guide.get("confidence") if price_guide else None,
            "price_guide_evidence_type": price_guide.get("evidence_type") if price_guide else None,
            "price": price,
            "currency": currency or "USD" if price is not None else None,
            "image": image,
            "url": url,
            "source": row.get("source") or row.get("platform") or "Unknown source",
            "condition": row.get("condition") or None,
            "listed": row.get("listed") or None,
            "checked": row.get("checked") or listings_payload.get("updated") or stamp,
            "active": True,
            "style_tags": tags,
            "pinterest_fit_score": style_score if board_match else None,
            "pinterest_match_count": len(matches),
            "pinterest_top_similarity": round(float(top_match.get("sim") or top_match.get("similarity") or 0), 3) if top_match else None,
            "pinterest_reference_title": top_match.get("title") if top_match else None,
            "pinterest_reference_file": top_match.get("src") if top_match else None,
            "price_target_usd": target,
            "price_position": price_position,
            "price_drop_percent": price_drop,
            "price_history": trail,
            "search_terms": [
                f"{brand} vintage handbag" if brand else "vintage leather handbag",
                " ".join(tags[:3]) + " vintage bag" if tags else "vintage designer shoulder bag",
            ],
        })

    # De-duplicate by canonical listing URL while retaining the best image-backed row.
    deduped = {}
    for item in current:
        key = str(item["url"]).split("#", 1)[0].rstrip("/").casefold()
        if key not in deduped or (item["pinterest_fit_score"] or 0) > (deduped[key]["pinterest_fit_score"] or 0):
            deduped[key] = item
    current = list(deduped.values())

    def rank(item: dict) -> tuple:
        price = item.get("price")
        within = item.get("price_position") in {"below_researched_buy_band", "within_researched_buy_band"}
        affordable_unpriced_brand = (
            item.get("price_target_usd") is None and price is not None and price <= 125
        )
        value_fit = within or affordable_unpriced_brand
        return (
            1 if value_fit else 0,
            int(item.get("brand_priority") or 0),
            1 if item.get("pinterest_fit_score") is not None else 0,
            item.get("pinterest_fit_score") or 0,
            1 if price is not None else 0,
            -(price or 999999),
        )

    ranked = sorted(current, key=rank, reverse=True)
    if ranked:
        # Rotate within the strongest style/value candidates, not the entire inventory.
        curation_pool = ranked[:min(32, len(ranked))]
        offset = (day.timetuple().tm_yday * 8) % len(curation_pool)
        rotated = curation_pool[offset:] + curation_pool[:offset]
        daily = rotated[:8]
    else:
        daily = []
    price_drops = sorted(
        [item for item in current if item.get("price_drop_percent") is not None],
        key=lambda item: (item.get("price_drop_percent") or 0, item.get("pinterest_fit_score") or 0),
        reverse=True,
    )[:12]

    references = []
    for ref in manifest.get("items") or []:
        if str(ref.get("category") or "").casefold() != "bags baby":
            continue
        file = str(ref.get("file") or "")
        references.append({
            "id": ref.get("id"),
            "board": "Bags Baby",
            "file": file,
            "title": re.sub(r"[-_]+", " ", pathlib.PurePosixPath(file).stem).strip(),
            "source": ref.get("source") or "pinterest-local",
        })

    guides_with_inventory = []
    for guide in guides:
        guide_copy = dict(guide)
        brand_name = str(guide.get("brand") or "").casefold()
        live_rows = [item for item in ranked if str(item.get("brand") or "").casefold() == brand_name]
        guide_copy["active_listing_count"] = len(live_rows)
        guide_copy["current_listings"] = [
            {
                "id": item["id"], "title": item["title"], "price": item["price"],
                "image": item["image"], "url": item["url"], "source": item["source"],
                "checked": item["checked"],
            }
            for item in live_rows[:4]
        ]
        guides_with_inventory.append(guide_copy)

    discovery_labels = []
    for label in research.get("discovery_labels") or []:
        label_copy = dict(label)
        brand_name = str(label.get("brand") or "").casefold()
        live_rows = [item for item in ranked if str(item.get("brand") or "").casefold() == brand_name]
        label_copy["active_listing_count"] = len(live_rows)
        label_copy["current_listings"] = [
            {
                "id": item["id"], "title": item["title"], "price": item["price"],
                "image": item["image"], "url": item["url"], "source": item["source"],
                "checked": item["checked"],
            }
            for item in live_rows[:4]
        ]
        discovery_labels.append(label_copy)

    payload = {
        "schema_version": 1,
        "updated": stamp,
        "research_updated": research.get("research_updated"),
        "currency": "USD",
        "summary": {
            "active_bag_listings": len(current),
            "daily_edit_count": len(daily),
            "price_drop_count": len(price_drops),
            "pinterest_bag_references": len(references),
            "price_history_items": sum(1 for trail in updated_history.values() if trail),
        },
        "pinterest_profile": research.get("pinterest_profile") or {},
        "pinterest_references": references,
        "pinterest_style_references": style_references,
        "pinterest_style_profile": style_profile,
        "featured_today": daily[0] if daily else None,
        "daily_picks": daily,
        "price_drops": price_drops,
        "tracked_listings": sorted(current, key=rank, reverse=True),
        "price_guides": guides_with_inventory,
        "style_price_guides": research.get("style_price_guides") or [],
        "discovery_labels": discovery_labels,
        "accessible_labels": research.get("accessible_labels") or [],
        "search_terms": list(dict.fromkeys(dynamic_style_terms + (research.get("pinterest_profile", {}).get("search_terms") or [])))[:48],
        "source_coverage": source_rows_for_bags(listings_payload.get("sources") or []),
        "price_method_note": (
            "Price history begins when Attic Radar first observes a listing. A missing listing is not assumed sold. "
            "Estimated buy bands are directional research guides, not appraisals or proof of a bargain. "
            "Only active listings with a USD or unspecified feed price are shown."
        ),
    }
    history_payload = {"schema_version": 1, "updated": stamp, "items": updated_history}
    return payload, history_payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Pinterest-led vintage handbag discovery data.")
    parser.add_argument("--listings", default="data/listings.json")
    parser.add_argument("--manifest", default="data/pinterest_manifest.json")
    parser.add_argument("--research", default="data/bag_research.json")
    parser.add_argument("--history", default="data/bag_price_history.json")
    parser.add_argument("--output", default="data/bag_intelligence.json")
    parser.add_argument("--shoe-guide", default="data/shoe_guide.json")
    parser.add_argument("--shoe-history", default="data/shoe_price_history.json")
    parser.add_argument("--shoe-output", default="data/shoe_intelligence.json")
    args = parser.parse_args()
    listings = read_json(pathlib.Path(args.listings), {})
    manifest = read_json(pathlib.Path(args.manifest), {})
    research = read_json(pathlib.Path(args.research), {})
    history_path = pathlib.Path(args.history)
    history = read_json(history_path, {"schema_version": 1, "items": {}})
    payload, updated_history = build_payload(listings, manifest, research, history)
    write_json(pathlib.Path(args.output), payload)
    write_json(history_path, updated_history)
    shoe_guide = read_json(pathlib.Path(args.shoe_guide), {})
    shoe_history_path = pathlib.Path(args.shoe_history)
    shoe_history = read_json(shoe_history_path, {"schema_version": 1, "items": {}})
    shoe_payload, updated_shoe_history = build_shoe_payload(listings, manifest, shoe_guide, shoe_history)
    write_json(pathlib.Path(args.shoe_output), shoe_payload)
    write_json(shoe_history_path, updated_shoe_history)
    print(
        "Shoe radar built: "
        f"{shoe_payload['summary']['active_shoe_listings']} active listings, "
        f"{shoe_payload['summary']['size_11_12_or_wide_count']} size 11/12 or wide mentions, "
        f"{shoe_payload['summary']['pinterest_shoe_references']} Pinterest references.",
        flush=True,
    )
    summary = payload["summary"]
    print(
        "Bag radar built: "
        f"{summary['active_bag_listings']} active listings, "
        f"{summary['daily_edit_count']} daily picks, "
        f"{summary['pinterest_bag_references']} Pinterest bag references, "
        f"{summary['price_drop_count']} observed price drops.",
        flush=True,
    )


if __name__ == "__main__":
    main()
