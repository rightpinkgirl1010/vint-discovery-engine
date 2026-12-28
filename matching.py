"""Conservative product-identity ranking for listing photos vs saved references.

CLIP supplies visual resemblance; item type and product identifiers determine whether
that resemblance can be promoted to a likely same-model match. Reused seller photos
are warnings, never proof that the physical item matches the reference.
"""
import re
import unicodedata


def _record_text(record):
    if isinstance(record, str):
        return record.lower()
    fields = [record.get(k, "") for k in
              ("title", "description", "category", "board", "section", "src", "name", "type",
               "brand", "model", "mpn", "sku", "product_id", "color", "material")]
    aspects = record.get("item_aspects") or record.get("localizedAspects") or {}
    if isinstance(aspects, dict):
        fields.extend(f"{k} {v}" for k, v in aspects.items())
    elif isinstance(aspects, list):
        fields.extend(
            f"{a.get('name', '')} {a.get('value', '')}"
            for a in aspects if isinstance(a, dict)
        )
    return " ".join(str(value or "") for value in fields).lower()


def item_type(record):
    """Infer a product category; unknown categories are deliberately conservative."""
    text = re.sub(r"[_/\\-]+", " ", _record_text(record))
    rules = [
        ("handbag", r"\b(handbag|purse|pocketbook|satchel|tote|clutch|shoulder bag|crossbody|hobo bag|wallet)\b|bags baby"),
        ("shoe", r"\b(shoe|shoes|footwear|boot|boots|heel|heels|sneaker|sneakers|loafer|loafers|mule|mules|sandal|sandals|mary jane|pump|pumps)\b|twinkle toes"),
        ("scarf", r"\b(scarf|scarves|shawl)\b"),
        ("belt", r"\b(belt|belts)\b"),
        ("jewelry", r"\b(jewelry|jewellery|necklace|bracelet|ring|earring|brooch|pendant)\b"),
        ("hat", r"\b(hat|hats|cap|beanie)\b"),
        ("coat", r"\b(coat|trench coat|pea coat|overcoat)\b"),
        ("jacket", r"\b(jacket|bomber|leather jacket|denim jacket|windbreaker)\b"),
        ("blazer", r"\b(blazer|sport coat)\b"),
        ("cardigan", r"\b(cardigan)\b"),
        ("sweater", r"\b(sweater|jumper|knitwear|grandpa sweater)\b"),
        ("hoodie", r"\b(hoodie|sweatshirt)\b"),
        ("shirt", r"\b(t shirt|tee|shirt|blouse|top)\b"),
        ("pants", r"\b(pants|trousers|jeans|denim|slacks)\b|bottom bitches"),
        ("skirt", r"\b(skirt)\b"),
        ("dress", r"\b(dress|gown)\b"),
    ]
    for kind, pattern in rules:
        if re.search(pattern, text):
            return kind
    return "unknown"


_NON_IDENTITY = {
    "vintage", "retro", "y2k", "90s", "80s", "70s", "new", "used", "rare",
    "authentic", "style", "fashion", "women", "woman", "mens", "men", "unisex",
    "black", "white", "brown", "tan", "beige", "red", "blue", "green", "pink",
    "purple", "yellow", "orange", "gray", "grey", "silver", "gold", "cream",
    "leather", "suede", "canvas", "denim", "cotton", "wool", "silk", "nylon",
    "polyester", "fabric", "metal", "plastic", "small", "medium", "large",
    "handbag", "purse", "bag", "shoe", "shoes", "boot", "boots", "coat",
    "jacket", "pants", "jeans", "dress", "shirt", "top", "skirt", "scarf",
    "sweater", "blazer", "hoodie", "sandal", "sneaker", "heel", "wallet",
}


def _norm(value):
    return re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFKD", str(value or "")).lower()).strip()


def _identity_evidence(listing, pin):
    """Require model/SKU evidence or a brand plus a distinctive shared model token."""
    if not isinstance(listing, dict) or not isinstance(pin, dict):
        return False
    for key in ("model", "mpn", "sku", "product_id"):
        left, right = _norm(listing.get(key)), _norm(pin.get(key))
        if left and right and left == right:
            return True
    left_brand, right_brand = _norm(listing.get("brand")), _norm(pin.get("brand"))
    if left_brand and right_brand and left_brand != right_brand:
        return False
    brand = left_brand or right_brand
    if not brand:
        return False
    # If one source lacks a structured brand field, require the brand to appear
    # explicitly in that source's own title/description rather than guessing it.
    listing_text = _norm(str(listing.get("title", "")) + " " + str(listing.get("description", "")))
    pin_text = _norm(str(pin.get("title", "")) + " " + str(pin.get("description", "")))
    if left_brand and not right_brand and not all(token in pin_text.split() for token in brand.split()):
        return False
    if right_brand and not left_brand and not all(token in listing_text.split() for token in brand.split()):
        return False
    def distinctive(record):
        tokens = set(re.findall(r"[a-z0-9]{4,}", _record_text(record)))
        return tokens - _NON_IDENTITY
    return bool(distinctive(listing) & distinctive(pin))


def calibrated_similarity(raw_score, listing, pin, exact=False):
    """Map raw CLIP resemblance to a conservative product-match confidence."""
    raw = max(0.0, min(1.0, float(raw_score)))
    listing_type, reference_type = item_type(listing), item_type(pin)
    if exact:
        # Reused images are a provenance warning, not proof of the physical product.
        return min(0.60, raw)
    if listing_type != reference_type or listing_type == "unknown":
        return min(0.50, raw * 0.50)
    if raw >= 0.90 and _identity_evidence(listing, pin):
        return min(0.95, 0.90 + (raw - 0.90) * 0.50)
    # Similar style/category is useful, but cannot masquerade as same-model certainty.
    if raw >= 0.74:
        return min(0.89, 0.55 + (raw - 0.74) * (0.34 / 0.16))
    return raw * (0.55 / 0.74)


def rank_pin_matches(scores, pins, limit=5, threshold=0.0, listing=None, exact_indices=None):
    if limit <= 0:
        return []
    reused_indices = set(exact_indices or ())
    ranked = sorted(
        ((float(score), index) for index, score in enumerate(scores) if index < len(pins)),
        key=lambda pair: (-pair[0], pair[1]),
    )
    matches, seen = [], set()
    for raw, index in ranked:
        pin = pins[index]
        reused = index in reused_indices
        if raw < threshold and not reused:
            continue
        src = pin.get("src", "")
        if src in seen:
            continue
        seen.add(src)
        similarity = raw if listing is None else calibrated_similarity(raw, listing, pin, exact=reused)
        matches.append({
            "src": src,
            "url": pin.get("url", ""),
            "board": pin.get("board", "Pinterest"),
            "sim": round(similarity, 3),
            "item_type": item_type(pin),
            "exact": False,
            "image_reuse_warning": reused,
            "same_model_evidence": bool(listing is not None and _identity_evidence(listing, pin)),
        })
        if len(matches) >= limit:
            break
    return matches



_MYSTERY_BUNDLE_PATTERNS = (
    r"\\bmystery\\s+(?:[a-z0-9]+\\s+){0,2}(?:bundle|box|bag|lot|pack|parcel)\\b",
    r"\\b(?:bundle|box|bag|lot|pack|parcel)\\s+(?:of\\s+)?mystery\\b",
    r"\\bsurprise\\s+(?:bundle|box|bag|lot|pack)\\b",
    r"\\bgrab\\s+bag\\b",
    r"\\brandom\\s+(?:clothing|clothes|fashion|accessory|accessories|jewelry|jewellery|shoe|shoes|purse|bag)\\s+(?:bundle|box|bag|lot|pack)\\b",
    r"\\b(?:contents|items)\\s+(?:are\\s+)?(?:a\\s+)?surprise\\b",
    r"\\byou\\s+get\\s+what\\s+you\\s+get\\b",
)

# Concrete item vocabulary used only to recognize a documented contents list.
_DOCUMENTED_ITEM_TERMS = re.compile(
    r"\\b(?:"
    r"purses?|handbags?|totes?|clutches|wallets?|"
    r"shoes?|boots?|sneakers?|heels?|sandals?|"
    r"jackets?|coats?|blazers?|sweaters?|cardigans?|hoodies?|"
    r"shirts?|tees?|blouses?|dresses?|skirts?|jeans|pants|trousers|"
    r"belts?|scarves?|hats?|jewell?ery|necklaces?|bracelets?|rings?|"
    r"earrings?|brooches?|"
    r""
    r")\\b",
    re.I,
)


def _has_documented_contents(record):
    """Return true when the seller actually identifies items in the bundle."""
    if not isinstance(record, dict):
        return False
    description = " ".join(str(record.get(key) or "") for key in
                           ("description", "subtitle", "item_aspects"))
    # A generic assurance such as 'see photos' is not enough; item names,
    # enumerated contents, or a clear item-by-item list are.
    if _DOCUMENTED_ITEM_TERMS.search(description):
        return True
    if re.search(r"(?:includes|contains|comes with|contents?:)\\s+[^.]{8,}", description, re.I):
        return True
    return False


def is_mystery_bundle(record):
    """Reject only bundles whose seller does not disclose what is included.

    Grab bags and bulk lots remain eligible when the description documents
    their contents. Vague single-item listings remain eligible as well.
    """
    if isinstance(record, str):
        text = record
    elif isinstance(record, dict):
        text = " ".join(str(record.get(key) or "") for key in
                        ("title", "description", "subtitle", "category"))
    else:
        return False
    normalized = re.sub(r"[_/-]+", " ", text.lower())
    flagged = any(re.search(pattern, normalized) for pattern in _MYSTERY_BUNDLE_PATTERNS)
    if not flagged:
        return False
    return not _has_documented_contents(record)
