"""Build the Pinterest-led handbag discovery feed and append observed price history.

This is an asking-price tracker, not a sold-comps valuation engine. It only records
prices from active, image-backed listings already present in the permitted inventory.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
from collections import Counter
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


def archetype_search_terms(archetypes: list[dict]) -> list[str]:
    vibe_terms = {
        "alt grunge": ["vintage black leather studded shoulder bag", "Y2K multi-zip hardware handbag"],
        "dark romantic": ["vintage burgundy black velvet shoulder bag", "dark romantic embellished leather baguette bag"],
        "boho": ["vintage brown suede fringe hobo bag"],
        "western vintage": ["vintage brown leather fringe shoulder bag"],
        "romantic coquette": ["vintage bow detail mini shoulder bag", "lace trim small leather handbag"],
        "glam y2k": ["Y2K metallic sequin mini shoulder bag", "rhinestone embellished baguette bag"],
        "90s casual": ["90s oversized slouchy shoulder bag", "vintage denim messenger bag"],
        "y2k": ["Y2K multi-pocket shoulder bag", "early 2000s east-west baguette bag"],
        "whimsigoth": ["vintage dark romantic tapestry shoulder bag", "black velvet embroidered handbag"],
        "goth": ["vintage black leather grommet shoulder bag", "dark romantic black leather handbag"],
        "grunge": ["vintage distressed leather shoulder bag", "90s black slouchy hobo bag"],
        "punk": ["vintage studded leather shoulder bag", "Y2K buckle hardware handbag"],
        "coquette": ["vintage bow detail baguette bag", "romantic mini shoulder bag lace trim"],
        "western": ["vintage brown suede fringe handbag", "western leather hobo bag"],
        "dark academia": ["vintage oxblood leather satchel", "dark brown structured leather shoulder bag"],
    }
    terms = []
    for archetype in archetypes:
        vibe = str(archetype.get("vibe") or "").casefold()
        for term in vibe_terms.get(vibe, []):
            if term not in terms:
                terms.append(term)
        colors = archetype.get("colors") or []
        materials = archetype.get("materials") or []
        details = archetype.get("details") or []
        color = str(colors[0]).casefold() if colors else ""
        material = str(materials[0]).casefold() if materials else "leather"
        if color and material in {"leather", "suede", "denim", "velvet", "canvas", "satin"}:
            term = f"vintage {color} {material} shoulder bag"
            if term not in terms:
                terms.append(term)
        detail = next((str(value).casefold() for value in details
                       if str(value).casefold() in {"buckle", "chain hardware", "contrast stitching",
                                                    "multi-pocket", "d-ring", "fringe", "patchwork",
                                                    "embroidery", "studs", "metallic", "rhinestone"}), "")
        if detail:
            term = f"vintage {detail} {material} handbag"
            if term not in terms:
                terms.append(term)
        if len(terms) >= 18:
            break
    return terms[:18]


def pinterest_style_context(manifest: dict, archetypes: list[dict]) -> tuple[list[dict], dict, list[str]]:
    items = [ref for ref in manifest.get("items") or [] if isinstance(ref, dict)]
    style_refs = [
        ref for ref in items
        if str(ref.get("category") or "").casefold() not in {"bags baby", "bags-baby"}
        and (ref.get("file") or ref.get("image_url"))
    ]
    quotas = {"outfits": 8, "on top": 2, "bottom bitches": 2, "twinkle toes": 2, "wrightcountryque": 2}
    selected = []
    for category, quota in quotas.items():
        candidates = [ref for ref in style_refs if str(ref.get("category") or "").casefold() == category]
        candidates.sort(key=lambda ref: (
            0 if ref.get("title") or ref.get("description") else 1,
            str(ref.get("file") or ref.get("id") or ""),
        ))
        if category == "outfits":
            rss = [ref for ref in candidates if ref.get("source") == "pinterest-rss"]
            local = [ref for ref in candidates if ref.get("source") == "pinterest-local"]
            selected.extend(rss[:4])
            selected.extend(local[:4])
            if len(rss[:4]) + len(local[:4]) < quota:
                used = {str(ref.get("id") or ref.get("pin_id") or ref.get("file")) for ref in selected}
                selected.extend(ref for ref in candidates
                                if str(ref.get("id") or ref.get("pin_id") or ref.get("file")) not in used)
        else:
            selected.extend(candidates[:quota])
    if len(selected) < 16:
        selected_ids = {str(ref.get("id") or ref.get("pin_id") or ref.get("file")) for ref in selected}
        remainder = [ref for ref in style_refs
                     if str(ref.get("id") or ref.get("pin_id") or ref.get("file")) not in selected_ids]
        remainder.sort(key=lambda ref: (
            str(ref.get("category") or "").casefold(),
            0 if ref.get("title") or ref.get("description") else 1,
            str(ref.get("file") or ref.get("id") or ""),
        ))
        selected.extend(remainder[:16 - len(selected)])
    style_references = []
    for ref in selected[:16]:
        file = str(ref.get("file") or "")
        title = str(ref.get("title") or "")
        if not title and file:
            stem = pathlib.PurePosixPath(file).stem
            title = (str(ref.get("category") or "Pinterest") + " reference"
                     if re.fullmatch(r"pinterest_(?:e1_)?\d+", stem, re.I)
                     else re.sub(r"[-_]+", " ", stem).strip())
        style_references.append({
            "id": ref.get("id") or ref.get("pin_id"),
            "category": ref.get("category") or "Pinterest style",
            "file": file or None,
            "image_url": ref.get("image_url"),
            "title": title or "Pinterest style reference",
            "url": ref.get("url"),
            "source": ref.get("source") or "pinterest-local",
        })

    patterns = {
        "industrial hardware": re.compile(r"industrial|hardware|d.?ring|buckle", re.I),
        "contrast stitching": re.compile(r"contrast.?stitch|contraststich", re.I),
        "dark brown / chocolate": re.compile(r"chocolate|dark.?brown|espresso|cognac", re.I),
        "black": re.compile(r"black", re.I),
        "oversized / slouchy": re.compile(r"oversiz|slouch|baggy", re.I),
        "patchwork / embroidery": re.compile(r"patchwork|embroider|tapestry|needlepoint", re.I),
        "plaid / camo": re.compile(r"plaid|camo|camouflage", re.I),
        "fur trim": re.compile(r"fur|faux.?fur", re.I),
        "lace / ruffle": re.compile(r"lace|ruffle|tiered", re.I),
        "leather / suede": re.compile(r"leather|suede", re.I),
    }
    counts = Counter()
    for ref in style_refs:
        text = " ".join(str(ref.get(key) or "") for key in ("title", "description", "filename", "file"))
        for label, pattern in patterns.items():
            if pattern.search(text):
                counts[label] += 1
    keywords = [label for label, _ in counts.most_common()]
    filename_terms = []
    if "industrial hardware" in keywords:
        filename_terms.append("Y2K industrial hardware multi-pocket shoulder bag")
    if "contrast stitching" in keywords:
        filename_terms.append("black leather handbag contrast stitching")
    if "dark brown / chocolate" in keywords:
        filename_terms.append("vintage chocolate brown leather hobo bag")
    if "oversized / slouchy" in keywords:
        filename_terms.append("oversized slouchy Y2K leather hobo bag")
    if "patchwork / embroidery" in keywords:
        filename_terms.append("vintage patchwork embroidered tapestry shoulder bag")
    if "plaid / camo" in keywords:
        filename_terms.append("vintage camo plaid messenger shoulder bag")
    if "fur trim" in keywords:
        filename_terms.append("vintage faux fur trim shoulder bag")
    if "lace / ruffle" in keywords:
        filename_terms.append("vintage lace ruffle detail handbag")
    categories = Counter(str(ref.get("category") or "Unknown") for ref in style_refs)
    archetype_terms = archetype_search_terms(archetypes)
    profile = {
        "style_reference_count": len(style_refs),
        "style_reference_categories": dict(categories),
        "style_keywords": keywords,
        "style_search_terms": filename_terms + archetype_terms,
        "style_archetypes": [
            {key: item.get(key) for key in (
                "id", "section", "label", "vibe", "descriptor", "reference_count",
                "colors", "materials", "silhouettes", "details", "styles",
            )}
            for item in archetypes[:18]
        ],
    }
    return style_references, profile, filename_terms + archetype_terms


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
        brand = identify_brand(str(row.get("title") or ""))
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
            "brand": brand,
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

    shop_all = listings_payload.get("shop_all") or {}
    archetypes = shop_all.get("pinterest_archetypes") or []
    style_references, style_profile, style_terms = pinterest_style_context(manifest, archetypes)

    references = []
    for ref in manifest.get("items") or []:
        if str(ref.get("category") or "").casefold() != "bags baby":
            continue
        file = str(ref.get("file") or "")
        references.append({
            "id": ref.get("id"),
            "board": "Bags Baby",
            "file": file,
            "title": ref.get("title") or re.sub(r"[-_]+", " ", pathlib.PurePosixPath(file).stem).strip(),
            "image_url": ref.get("image_url"),
            "url": ref.get("url"),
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

    pinterest_profile = dict(research.get("pinterest_profile") or {})
    pinterest_profile.update(style_profile)
    archetype_status = shop_all.get("archetype_matching") or {}
    pinterest_profile["archetype_reference_count"] = archetype_status.get("reference_count", 0)
    pinterest_profile["visual_tagged_reference_count"] = archetype_status.get("visual_tagged_reference_count", 0)
    search_terms = list(dict.fromkeys(
        (research.get("pinterest_profile", {}).get("search_terms") or []) + style_terms
    ))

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
            "pinterest_style_references": int(style_profile.get("style_reference_count") or len(style_references)),
            "pinterest_archetype_count": len(archetypes),
            "price_history_items": sum(1 for trail in updated_history.values() if trail),
        },
        "pinterest_profile": pinterest_profile,
        "pinterest_references": references,
        "pinterest_style_references": style_references,
        "featured_today": daily[0] if daily else None,
        "daily_picks": daily,
        "price_drops": price_drops,
        "tracked_listings": sorted(current, key=rank, reverse=True),
        "price_guides": guides_with_inventory,
        "style_price_guides": research.get("style_price_guides") or [],
        "discovery_labels": discovery_labels,
        "accessible_labels": research.get("accessible_labels") or [],
        "search_terms": search_terms,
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
    args = parser.parse_args()
    listings = read_json(pathlib.Path(args.listings), {})
    manifest = read_json(pathlib.Path(args.manifest), {})
    research = read_json(pathlib.Path(args.research), {})
    history_path = pathlib.Path(args.history)
    history = read_json(history_path, {"schema_version": 1, "items": {}})
    payload, updated_history = build_payload(listings, manifest, research, history)
    write_json(pathlib.Path(args.output), payload)
    write_json(history_path, updated_history)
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
