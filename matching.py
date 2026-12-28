"""Conservative Pinterest matching with explicit visual evidence by dimension."""
import re
import unicodedata


def _norm(value):
    return re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFKD", str(value or "")).lower()).strip()


def _record_fields(record):
    if not isinstance(record, dict):
        return {"title": str(record or "")}
    fields = {}
    for key in ("title", "name", "description", "category", "product_type", "item_type",
                "garment_type", "type", "brand", "manufacturer", "model", "model_name",
                "color", "colour", "material", "fabric", "fabric_type", "upper_material",
                "pattern", "print", "silhouette", "fit", "cut", "style", "aesthetic", "vibe", "era"):
        if record.get(key):
            fields[key] = str(record[key])
    aspects = record.get("item_aspects") or record.get("localizedAspects") or {}
    if isinstance(aspects, dict):
        for key, value in aspects.items():
            if value:
                fields[str(key).lower().replace(" ", "_")] = str(value)
    elif isinstance(aspects, list):
        for aspect in aspects:
            if isinstance(aspect, dict) and aspect.get("name") and aspect.get("value"):
                fields[str(aspect["name"]).lower().replace(" ", "_")] = str(aspect["value"])
    return fields


def _semantic_text(record):
    fields = _record_fields(record)
    # Pinterest board/section names are organizational labels, never item evidence.
    keys = ("title", "name", "description", "category", "product_type", "item_type",
            "garment_type", "type")
    return " ".join(fields.get(key, "") for key in keys).lower()


_TYPE_RULES = [
    ("handbag", r"\b(handbag|purse|pocketbook|satchel|tote|clutch|shoulder bag|crossbody|hobo bag|wallet)\b"),
    ("shoe", r"\b(shoe|shoes|footwear|boot|boots|heel|heels|sneaker|sneakers|loafer|loafers|mule|mules|sandal|sandals|mary jane|pump|pumps|flat shoes)\b"),
    ("scarf", r"\b(scarf|scarves|shawl)\b"),
    ("belt", r"\b(belt|belts)\b"),
    ("jewelry", r"\b(jewelry|jewellery|necklace|bracelet|ring|earring|brooch|pendant)\b"),
    ("hat", r"\b(hat|hats|cap|beanie)\b"),
    # All true outer layers share a compatibility family; silhouette still separates them.
    ("outerwear", r"\b(coat|trench|pea coat|overcoat|jacket|bomber|windbreaker|blazer|sport coat|cardigan|duster|cape|bolero|parka|anorak|outerwear)\b"),
    ("dress", r"\b(dress|gown|shirt dress|sweater dress|slip dress|maxi dress|mini dress|midi dress)\b"),
    ("knit_top", r"\b(sweater|jumper|knitwear|pullover|knit top|turtleneck)\b"),
    ("hoodie", r"\b(hoodie|sweatshirt)\b"),
    ("top", r"\b(t shirt|tee|shirt|blouse|top|jersey|tank top|camisole|henley)\b"),
    ("pants", r"\b(pants|trousers|jeans|slacks|leggings|shorts|cargo pants)\b"),
    ("skirt", r"\b(skirt)\b"),
]


def item_type(record):
    text = re.sub(r"[_/\\-]+", " ", _semantic_text(record))
    for kind, pattern in _TYPE_RULES:
        if re.search(pattern, text):
            return kind
    if isinstance(record, dict):
        visual = record.get("visual_attributes") or {}
        category = record.get("visual_category") or (
            visual.get("category") if isinstance(visual, dict) else None
        )
        if isinstance(category, (list, tuple)):
            category = category[0] if category else None
        if category in {kind for kind, _ in _TYPE_RULES}:
            return category
    return "unknown"


_COLOR_ALIASES = {
    "black": ("black", "jet black"), "white": ("white", "ivory", "off white"),
    "cream": ("cream", "ecru"), "beige": ("beige", "nude"),
    "tan": ("tan", "camel", "khaki"), "brown": ("brown", "chocolate", "espresso"),
    "red": ("red", "crimson", "scarlet"), "burgundy": ("burgundy", "wine", "oxblood", "maroon"),
    "orange": ("orange", "rust", "terracotta"), "yellow": ("yellow", "mustard"),
    "green": ("green", "olive", "sage", "emerald", "forest green"),
    "blue": ("blue", "navy", "teal", "turquoise", "cobalt"),
    "purple": ("purple", "violet", "lilac", "lavender"),
    "pink": ("pink", "rose", "fuchsia", "magenta"),
    "gray": ("gray", "grey", "charcoal"), "silver": ("silver", "metallic silver"),
    "gold": ("gold", "metallic gold"),
}
_MATERIAL_ALIASES = {
    "knit": ("knit", "knitted", "knitwear", "crochet", "crocheted", "ribbed knit", "cable knit"),
    "wool": ("wool", "cashmere", "mohair", "angora", "alpaca"),
    "cotton": ("cotton",), "silk": ("silk",), "satin": ("satin",),
    "leather": ("leather", "faux leather", "vegan leather", "pu leather"),
    "suede": ("suede",), "denim": ("denim",), "velvet": ("velvet",),
    "lace": ("lace",), "linen": ("linen",), "polyester": ("polyester",),
    "nylon": ("nylon",), "fur": ("fur", "faux fur"), "acrylic": ("acrylic",),
    "canvas": ("canvas",), "tweed": ("tweed",), "chiffon": ("chiffon",),
    "mesh": ("mesh",), "corduroy": ("corduroy",),
}
_PATTERN_ALIASES = {
    "stripe": ("stripe", "striped", "pinstripe"), "plaid": ("plaid", "tartan", "checkered", "checked"),
    "floral": ("floral", "flower print", "botanical"), "animal": ("animal print", "leopard", "zebra", "snake print"),
    "polka_dot": ("polka dot", "polka dots", "dotted"), "paisley": ("paisley",),
    "geometric": ("geometric",), "argyle": ("argyle",), "houndstooth": ("houndstooth",),
    "tie_dye": ("tie dye", "tie-dye"), "graphic": ("graphic", "logo print"),
    "solid": ("solid", "plain"),
}
_SILHOUETTE_ALIASES = {
    "oversized": ("oversized", "oversize"), "fitted": ("fitted", "bodycon", "body con"),
    "cropped": ("cropped", "crop"), "longline": ("longline", "long line"),
    "maxi": ("maxi", "ankle length", "floor length"), "midi": ("midi",),
    "mini": ("mini", "short length"), "a_line": ("a line", "a-line"),
    "wide_leg": ("wide leg", "wide-leg"), "straight_leg": ("straight leg", "straight-leg"),
    "bootcut": ("bootcut", "boot cut"), "flared": ("flared", "flare"),
    "slim": ("slim fit", "slim"), "relaxed": ("relaxed fit", "relaxed"),
    "boxy": ("boxy",), "high_waisted": ("high waisted", "high-rise", "high rise"),
    "low_rise": ("low rise", "low-rise"), "tailored": ("tailored",),
    "wrap": ("wrap", "wrap front"), "double_breasted": ("double breasted",),
    "single_breasted": ("single breasted",), "structured": ("structured",),
    "loose": ("loose fit", "loose"), "long": ("long length", "long sleeve"),
}
_STYLE_ALIASES = {
    "goth": ("goth", "gothic"), "boho": ("boho", "bohemian"),
    "grunge": ("grunge",), "punk": ("punk",), "y2k": ("y2k",),
    "romantic": ("romantic",), "coquette": ("coquette",), "western": ("western",),
    "preppy": ("preppy",), "mod": ("mod",), "minimalist": ("minimalist",),
    "70s": ("70s", "1970s"), "80s": ("80s", "1980s"), "90s": ("90s", "1990s"),
}


def _extract_terms(record, field_names, aliases):
    fields = _record_fields(record)
    explicit = " ".join(fields.get(name, "") for name in field_names if fields.get(name))
    descriptive = " ".join(fields.get(k, "") for k in ("title", "name", "description", "category"))
    visual = record.get("visual_attributes") if isinstance(record, dict) else {}
    visual_key = "style" if "aesthetic" in field_names else field_names[0]
    visual_value = visual.get(visual_key, "") if isinstance(visual, dict) else ""
    if isinstance(visual_value, (list, tuple, set)):
        visual_value = " ".join(str(value) for value in visual_value)
    # When the image model has a confident visual read, trust that over seller wording.
    text = str(visual_value) if visual_value else explicit + " " + descriptive
    normalized = _norm(text)
    found = set()
    for canonical, variants in aliases.items():
        for variant in variants:
            if re.search(r"(?<![a-z0-9])" + re.escape(_norm(variant)) + r"(?![a-z0-9])", normalized):
                found.add(canonical)
                break
    return found


def _sets(record):
    return {
        "color": _extract_terms(record, ("color", "colour"), _COLOR_ALIASES),
        "material": _extract_terms(record, ("material", "fabric", "fabric_type", "upper_material"), _MATERIAL_ALIASES),
        "silhouette": _extract_terms(record, ("silhouette", "fit", "cut"), _SILHOUETTE_ALIASES),
        "pattern": _extract_terms(record, ("pattern", "print"), _PATTERN_ALIASES),
        "style": _extract_terms(record, ("aesthetic", "style", "era", "vibe"), _STYLE_ALIASES),
    }


def _overlap(left, right):
    if not left or not right:
        return None
    return len(left & right) / len(left | right)


def _brand(listing, pin):
    left = _record_fields(listing)
    right = _record_fields(pin)
    lb = _norm(left.get("brand") or left.get("manufacturer"))
    rb = _norm(right.get("brand") or right.get("manufacturer"))
    return lb, rb


def _identity_evidence(listing, pin):
    left, right = _record_fields(listing), _record_fields(pin)
    for key in ("model", "model_name", "mpn", "sku", "product_id"):
        a, b = _norm(left.get(key)), _norm(right.get(key))
        if a and b and a == b:
            return True
    lb, rb = _brand(listing, pin)
    if lb and rb and lb != rb:
        return False
    return bool(lb and rb and lb == rb and
                (_norm(left.get("model")) and _norm(left.get("model")) == _norm(right.get("model"))))


def _visual_category(record):
    if not isinstance(record, dict):
        return None
    visual = record.get("visual_attributes") or {}
    category = record.get("visual_category") or (
        visual.get("category") if isinstance(visual, dict) else None
    )
    if isinstance(category, (list, tuple)):
        category = category[0] if category else None
    return category if category in {kind for kind, _ in _TYPE_RULES} else None


def _evidence(listing, pin, raw):
    lt, pt = item_type(listing), item_type(pin)
    lv, pv = _visual_category(listing), _visual_category(pin)
    left, right = _sets(listing), _sets(pin)
    category_conflict = bool((lv and lt != "unknown" and lv != lt) or
                             (pv and pt != "unknown" and pv != pt) or
                             (lv and pv and lv != pv))
    category_match = lt != "unknown" and pt != "unknown" and lt == pt and not category_conflict
    dimensions = {"category": "match" if category_match else
                  "conflict" if category_conflict or (lt != "unknown" and pt != "unknown" and lt != pt)
                  else "unknown"}
    overlaps = {}
    for name in ("color", "material", "silhouette", "pattern", "style"):
        value = _overlap(left[name], right[name])
        overlaps[name] = value
        dimensions[name] = "unknown" if value is None else "match" if value > 0 else "conflict"
    lb, rb = _brand(listing, pin)
    dimensions["brand"] = "unknown" if not (lb and rb) else "match" if lb == rb else "conflict"
    identity = _identity_evidence(listing, pin)
    # CLIP cosine is a broad image signal, not a per-attribute judgment.
    clip_fit = max(0.0, min(1.0, (float(raw) - 0.15) / 0.65))
    weights = {"category": .22, "clip": .20, "color": .18, "material": .16,
               "silhouette": .14, "pattern": .06, "style": .02, "brand": .02}
    values = {
        "category": 1.0 if dimensions["category"] == "match" else 0.0,
        "clip": clip_fit,
        "color": overlaps["color"] or 0.0,
        "material": overlaps["material"] or 0.0,
        "silhouette": overlaps["silhouette"] or 0.0,
        "pattern": overlaps["pattern"] or 0.0,
        "style": overlaps["style"] or 0.0,
        "brand": 1.0 if dimensions["brand"] == "match" else 0.0,
    }
    score = sum(weights[key] * values[key] for key in weights)
    if identity and not (lb and rb and lb != rb):
        score = min(1.0, score + .02)
    if not category_match:
        score = 0.0
    return round(score, 3), dimensions, overlaps, identity, clip_fit


def _match_reason(dimensions, overlaps, identity, brand_conflict):
    if identity:
        return "Possible same model · verify source details"
    if brand_conflict:
        return "Brand differs; visual compatibility only"
    labels = []
    for key, label in (("color", "color"), ("material", "fabric"), ("silhouette", "silhouette"),
                       ("pattern", "pattern"), ("style", "style")):
        if dimensions.get(key) == "match":
            labels.append(label)
    if labels:
        return "Shared " + ", ".join(labels)
    return "No confirmed color, fabric, silhouette, or pattern overlap"


def calibrated_similarity(raw_score, listing, pin, exact=False):
    raw = max(0.0, min(1.0, float(raw_score)))
    score, _, _, _, _ = _evidence(listing, pin, raw)
    # Reused photos are a data-quality warning, never proof of a visual match.
    return min(0.20, score) if exact else score


def rank_pin_matches(scores, pins, limit=5, threshold=0.0, listing=None, exact_indices=None):
    if limit <= 0:
        return []
    reused_indices = set(exact_indices or ())
    ranked = []
    for index, score in enumerate(scores):
        if index >= len(pins):
            continue
        raw = max(0.0, min(1.0, float(score)))
        reused = index in reused_indices
        pin = pins[index]
        if raw < threshold and not reused:
            continue
        if listing is not None:
            left_type, right_type = item_type(listing), item_type(pin)
            if left_type == "unknown" or right_type == "unknown" or left_type != right_type:
                continue
            _, category_evidence, _, _, _ = _evidence(listing, pin, raw)
            if category_evidence.get("category") != "match":
                continue
            if raw < 0.20 and not reused:
                continue
        similarity = raw if listing is None else calibrated_similarity(raw, listing, pin, exact=reused)
        ranked.append((similarity, raw, index, reused))
    ranked.sort(key=lambda item: (-item[0], -item[1], item[2]))
    matches, seen = [], set()
    for similarity, raw, index, reused in ranked:
        pin = pins[index]
        src = pin.get("src", "")
        if src in seen:
            continue
        seen.add(src)
        dimensions, overlaps = {}, {}
        identity = False
        conflict = False
        if listing is not None:
            _, dimensions, overlaps, identity, clip_fit = _evidence(listing, pin, raw)
            lb, rb = _brand(listing, pin)
            conflict = bool(lb and rb and lb != rb)
        else:
            clip_fit = None
        matches.append({
            "src": src, "url": pin.get("url", ""), "board": pin.get("board", "Pinterest"),
            "section": pin.get("section", ""), "sim": round(similarity, 3),
            "raw_sim": round(raw, 3), "item_type": item_type(pin),
            "listing_type": item_type(listing) if listing is not None else "unknown",
            "exact": False, "image_reuse_warning": reused, "same_model_evidence": identity,
            "match_reason": _match_reason(dimensions, overlaps, identity, conflict)
                if listing is not None else "Visual resemblance · listing details unavailable",
            "match_evidence": dimensions,
            "attribute_overlap": {key: round(value, 3) if value is not None else None
                                   for key, value in overlaps.items()},
            "clip_fit": round(clip_fit, 3) if clip_fit is not None else None,
        })
        if len(matches) >= limit:
            break
    return matches
