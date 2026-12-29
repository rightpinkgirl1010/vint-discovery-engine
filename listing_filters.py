"""Conservative filter for opaque bundles and grab-bags.

A listing is kept when the seller documents the contents (for example,
"lot of 10 graphic tees" or a grab bag listing the actual categories/items).
Blind/mystery assortments without a concrete contents list are rejected.
"""
import re


_BUNDLE_SIGNAL = re.compile(
    r"\b(?:mystery|blind|surprise|random|assorted|unknown|unrevealed|"
    r"grab[\s-]?bags?|bundles?|bulk lots?|lots? of|multi[\s-]?packs?)\b",
    re.I,
)
_STRONG_AMBIGUITY = re.compile(
    r"\b(?:mystery|blind|surprise|random|assorted|unknown|unrevealed|grab[\s-]?bags?)\b",
    re.I,
)
_QUANTITY = re.compile(
    r"\b(?:\d+\s*[- ]?\s*(?:pieces?|items?|pcs?)|"
    r"\d+\s+(?:(?:[\w'-]+)\s+){0,3}(?:shirts?|tees?|tops?|blouses?|"
    r"jackets?|coats?|skirts?|pants|jeans|dresses?|shoes?|boots?|bags?|"
    r"handbags?|accessories|sweaters?|hoodies?|pairs?))\b",
    re.I,
)
_CONTENTS_MARKER = re.compile(
    r"\b(?:includes?|including|contains?|contents?|what(?:'|’)s included|"
    r"items? shown|pictured items?|listing includes|comes with)\b|[:;•]",
    re.I,
)
_SPECIFIC_DETAIL = re.compile(
    r"\b(?:black|brown|red|blue|green|white|cream|pink|purple|silver|gold|"
    r"leather|denim|wool|velvet|lace|silk|suede|satin|floral|plaid|striped)\b",
    re.I,
)
_ITEM_GROUPS = {
    "tops": r"\b(?:shirts?|tees?|t[ -]?shirts?|tops?|blouses?|sweaters?|hoodies?|cardigans?|pullovers?)\b",
    "bottoms": r"\b(?:skirts?|pants|trousers|jeans|shorts?)\b",
    "outerwear": r"\b(?:jackets?|coats?|blazers?|vests?|capes?|parkas?|windbreakers?)\b",
    "dresses": r"\b(?:dresses?|gowns?|jumpsuits?|rompers?)\b",
    "footwear": r"\b(?:shoes?|boots?|sneakers?|heels?|pumps?|loafers?|sandals?|flats?)\b",
    "bags": r"\b(?:bags?|handbags?|purses?|totes?|clutches?|crossbodies?)\b",
    "accessories": r"\b(?:accessories|belts?|hats?|scarves?|gloves?)\b",
    "jewelry": r"\b(?:jewelry|jewellery|necklaces?|earrings?|bracelets?|brooches?|rings?)\b",
}



# Brand and name exclusions apply at collection, manual import, and matching boundaries.
_EXCLUDED_NAME = re.compile(r"\b(?:sean(?:\s+john)?|akademiks|baby[\s_-]*me)\b", re.I)


def contains_excluded_name(value):
    """Return True when text names a brand/person excluded from Attic Radar."""
    return bool(_EXCLUDED_NAME.search(str(value or "")))


def is_excluded_listing(row):
    """Identify a listing that names an excluded brand/person in its product fields."""
    if not isinstance(row, dict):
        return False
    fields = (
        "title", "name", "description", "brand", "brand_name", "maker",
        "manufacturer", "model", "model_name",
    )
    return any(contains_excluded_name(row.get(field)) for field in fields)


def is_excluded_reference(row):
    """Identify a Pinterest reference that names an excluded brand/person."""
    if not isinstance(row, dict):
        return False
    fields = (
        "title", "name", "description", "brand", "brand_name", "manufacturer",
        "src", "url", "pin_url", "board", "section",
    )
    return any(contains_excluded_name(row.get(field)) for field in fields)


def filter_excluded_listings(rows):
    """Return (kept rows, excluded count) for excluded brand/person records."""
    kept = []
    excluded = 0
    for row in rows or []:
        if is_excluded_listing(row):
            excluded += 1
            continue
        kept.append(row)
    return kept, excluded

def documented_bundle_categories(title, description=""):
    text = f"{title or ''} {description or ''}"
    groups = {group for group, pattern in _ITEM_GROUPS.items() if re.search(pattern, text, re.I)}
    # "Grab bag" is bundle language, not proof that an actual handbag is included.
    if re.search(r"\bgrab[\s-]?bags?\b", text, re.I) and not re.search(
        r"\b(?:handbags?|purses?|totes?|clutches?|crossbodies)\b", text, re.I
    ):
        groups.discard("bags")
    return groups


def is_ambiguous_bundle(title, description=""):
    """Return True only when bundle language appears without adequate contents detail."""
    text = f"{title or ''} {description or ''}".strip()
    if not text or not _BUNDLE_SIGNAL.search(text):
        return False
    categories = documented_bundle_categories(title, description)
    quantity = bool(_QUANTITY.search(text))
    explicit_contents = bool(_CONTENTS_MARKER.search(text))
    detailed = bool(_SPECIFIC_DETAIL.search(text))
    if _STRONG_AMBIGUITY.search(text):
        documented = (
            (explicit_contents and len(categories) >= 2)
            or (quantity and len(categories) >= 3)
            or (explicit_contents and quantity and len(categories) >= 1 and detailed)
        )
        return not documented
    documented = len(categories) >= 2 or (quantity and len(categories) >= 1)
    return not documented


def filter_ambiguous_bundles(rows):
    """Return (kept rows, excluded count) for listing dictionaries."""
    kept = []
    excluded = 0
    for row in rows or []:
        if is_ambiguous_bundle(
            row.get("title", ""),
            row.get("description", ""),
        ):
            excluded += 1
            continue
        kept.append(row)
    return kept, excluded
