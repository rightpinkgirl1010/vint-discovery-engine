"""Specific, conservative Pinterest reference matching for resale listings."""
import re
import unicodedata


def _norm(value):
    return re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFKD", str(value or "")).lower()).strip()


def _values(record, keys):
    if not isinstance(record, dict):
        return []
    return [str(record.get(key) or "") for key in keys if record.get(key)]


def _record_text(record):
    if isinstance(record, str):
        return record.lower()
    fields = _values(record, ("title", "description", "category", "board", "section",
                              "name", "type", "brand", "model", "mpn", "sku",
                              "product_id", "color", "material"))
    aspects = record.get("item_aspects") or record.get("localizedAspects") or {}
    if isinstance(aspects, dict):
        fields.extend(f"{k} {v}" for k, v in aspects.items())
    elif isinstance(aspects, list):
        fields.extend(f"{a.get('name', '')} {a.get('value', '')}"
                      for a in aspects if isinstance(a, dict))
    return " ".join(fields).lower()


_TYPE_RULES = [
    ("handbag", r"\b(handbag|purse|pocketbook|satchel|tote|clutch|shoulder bag|crossbody|hobo bag|wallet)\b|bags baby"),
    ("shoe", r"\b(shoe|shoes|footwear|boot|boots|heel|heels|sneaker|sneakers|loafer|loafers|mule|mules|sandal|sandals|mary jane|pump|pumps)\b|twinkle toes"),
    ("scarf", r"\b(scarf|scarves|shawl)\b"), ("belt", r"\b(belt|belts)\b"),
    ("jewelry", r"\b(jewelry|jewellery|necklace|bracelet|ring|earring|brooch|pendant)\b"),
    ("hat", r"\b(hat|hats|cap|beanie)\b"), ("coat", r"\b(coat|trench coat|pea coat|overcoat)\b"),
    ("jacket", r"\b(jacket|bomber|leather jacket|denim jacket|windbreaker)\b"),
    ("blazer", r"\b(blazer|sport coat)\b"), ("cardigan", r"\b(cardigan)\b"),
    ("sweater", r"\b(sweater|jumper|knitwear|grandpa sweater)\b"),
    ("hoodie", r"\b(hoodie|sweatshirt)\b"), ("shirt", r"\b(t shirt|tee|shirt|blouse|top)\b|on top"),
    ("pants", r"\b(pants|trousers|jeans|denim|slacks)\b|bottom bitches"),
    ("skirt", r"\b(skirt)\b"), ("dress", r"\b(dress|gown)\b"),
]


def item_type(record):
    text = re.sub(r"[_/\\-]+", " ", _record_text(record))
    for kind, pattern in _TYPE_RULES:
        if re.search(pattern, text):
            return kind
    return "unknown"


_NON_IDENTITY = set("""
vintage retro y2k 90s 80s 70s new used rare authentic style fashion women woman
mens men unisex black white brown tan beige red blue green pink purple yellow
orange gray grey silver gold cream leather suede canvas denim cotton wool silk
nylon polyester fabric metal plastic small medium large handbag purse bag shoe
shoes boot boots coat jacket pants jeans dress shirt top skirt scarf sweater
blazer hoodie sandal sneaker heel wallet crossbody shoulder tote
""".split())


def _tokens(record):
    if not isinstance(record, dict):
        return set(re.findall(r"[a-z0-9]{3,}", _norm(record)))
    text = " ".join(_values(record, ("title", "description", "brand", "model", "mpn",
                                      "sku", "product_id", "color", "material", "category")))
    aspects = record.get("item_aspects") or record.get("localizedAspects") or {}
    if isinstance(aspects, dict):
        text += " " + " ".join(f"{k} {v}" for k, v in aspects.items())
    return {t for t in re.findall(r"[a-z0-9]{3,}", _norm(text)) if t not in _NON_IDENTITY}


def _field(record, names):
    if not isinstance(record, dict):
        return ""
    for name in names:
        if record.get(name):
            return _norm(record[name])
    aspects = record.get("item_aspects") or record.get("localizedAspects") or {}
    if isinstance(aspects, dict):
        for name in names:
            if aspects.get(name):
                return _norm(aspects[name])
    return ""


def _brand(listing, pin):
    return _field(listing, ("brand", "manufacturer")), _field(pin, ("brand", "manufacturer"))


def _identity_evidence(listing, pin):
    if not isinstance(listing, dict) or not isinstance(pin, dict):
        return False
    for key in ("model", "model_name", "mpn", "sku", "product_id"):
        left, right = _field(listing, (key,)), _field(pin, (key,))
        if left and right and left == right:
            return True
    left_brand, right_brand = _brand(listing, pin)
    if left_brand and right_brand and left_brand != right_brand:
        return False
    brand = left_brand or right_brand
    if not brand:
        return False
    left_tokens, right_tokens = _tokens(listing), _tokens(pin)
    if left_brand and not right_brand and not set(brand.split()).issubset(
            right_tokens | set(_norm(pin.get("title", "")).split())):
        return False
    if right_brand and not left_brand and not set(brand.split()).issubset(
            left_tokens | set(_norm(listing.get("title", "")).split())):
        return False
    return bool((left_tokens & right_tokens) - set(brand.split()))


def _feature_overlap(listing, pin, keys):
    left, right = _field(listing, keys), _field(pin, keys)
    return None if not left or not right else left == right


def _match_reason(listing, pin, identity, same_type, brand_conflict):
    if brand_conflict:
        return "Brand conflict · style resemblance only"
    if identity:
        return "Brand/model details agree"
    overlaps = [label for label, keys in (
        ("color", ("color", "colour")), ("material", ("material", "fabric", "upper_material")),
        ("model", ("model", "model_name")),
    ) if _feature_overlap(listing, pin, keys) is True]
    if not same_type:
        return "Different or unconfirmed item type"
    if overlaps:
        return "Similar item type · shared " + " and ".join(overlaps)
    return "Visual/style resemblance · identity unconfirmed"


def calibrated_similarity(raw_score, listing, pin, exact=False):
    raw = max(0.0, min(1.0, float(raw_score)))
    listing_type, pin_type = item_type(listing), item_type(pin)
    if exact:
        return min(0.60, raw)
    if listing_type == "unknown" or pin_type == "unknown" or listing_type != pin_type:
        return min(0.25, raw * 0.25)
    left_brand, right_brand = _brand(listing, pin)
    if left_brand and right_brand and left_brand != right_brand:
        return min(0.64, raw * 0.64)
    identity = _identity_evidence(listing, pin)
    if identity and raw >= 0.78:
        return min(0.97, 0.90 + (raw - 0.78) * 0.32)
    feature_hits = sum(_feature_overlap(listing, pin, keys) is True for keys in (
        ("color", "colour"), ("material", "fabric", "upper_material")))
    distinctive = len(_tokens(listing) & _tokens(pin))
    bonus = min(0.06, feature_hits * 0.025 + min(distinctive, 3) * 0.01)
    return min(0.87, max(0.0, 0.36 + raw * 0.43 + bonus))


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
        if listing is not None and not reused:
            left_type, right_type = item_type(listing), item_type(pin)
            # Do not fill the reference strip with unrelated or unclassifiable items.
            if left_type == "unknown" or right_type == "unknown" or left_type != right_type:
                continue
            if raw < 0.25:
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
        same_type = item_type(listing) == item_type(pin) and item_type(listing) != "unknown"
        left_brand, right_brand = _brand(listing, pin)
        conflict = bool(left_brand and right_brand and left_brand != right_brand)
        identity = bool(listing is not None and _identity_evidence(listing, pin))
        matches.append({
            "src": src, "url": pin.get("url", ""), "board": pin.get("board", "Pinterest"),
            "section": pin.get("section", ""), "sim": round(similarity, 3), "raw_sim": round(raw, 3),
            "item_type": item_type(pin),
            "listing_type": item_type(listing) if listing is not None else "unknown",
            "exact": False, "image_reuse_warning": reused, "same_model_evidence": identity,
            "match_reason": _match_reason(listing, pin, identity, same_type, conflict)
                if listing is not None else "Visual resemblance · listing details unavailable",
        })
        if len(matches) >= limit:
            break
    return matches
