"""Category-aware ranking for listing photos against saved visual references."""
import os
import re


def item_type(record):
    """Infer a specific product type from listing text and reference board/file labels."""
    if isinstance(record, str):
        text = record.lower()
    else:
        fields = [record.get(k, "") for k in
                  ("title", "description", "category", "board", "src", "name", "type")]
        text = " ".join(str(value or "") for value in fields).lower()
    text = re.sub(r"[_/\\-]+", " ", text)
    rules = [
        ("handbag", r"\b(handbag|purse|pocketbook|satchel|tote|clutch|shoulder bag|crossbody|hobo bag)\b|bags baby"),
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
        ("pants", r"\b(pants|trousers|jeans|denim|slacks)\b"),
        ("skirt", r"\b(skirt)\b"),
        ("dress", r"\b(dress|gown)\b"),
    ]
    for kind, pattern in rules:
        if re.search(pattern, text):
            return kind
    return "unknown"


def calibrated_similarity(raw_score, listing, pin, exact=False):
    """Return a user-facing 0..1 score; cross-item-type resemblance is capped at 50%."""
    if exact:
        return 1.0
    raw = max(0.0, min(1.0, float(raw_score)))
    listing_type, reference_type = item_type(listing), item_type(pin)
    if listing_type != reference_type or listing_type == "unknown":
        return min(0.50, raw * 0.50)
    if raw >= 0.90:
        # Reserve 90–95% for exceptionally close, same-item-type visual matches.
        return min(0.95, 0.90 + (raw - 0.90) * 0.50)
    if raw >= 0.74:
        return 0.55 + (raw - 0.74) * (0.35 / 0.16)
    return raw * (0.55 / 0.74)


def rank_pin_matches(scores, pins, limit=5, threshold=0.74, listing=None, exact_indices=None):
    if limit <= 0:
        return []
    exact_indices = set(exact_indices or ())
    ranked = sorted(
        ((float(score), index) for index, score in enumerate(scores) if index < len(pins)),
        key=lambda pair: (-pair[0], pair[1]),
    )
    matches = []
    seen = set()
    for raw, index in ranked:
        pin = pins[index]
        exact = index in exact_indices
        if raw < threshold and not exact:
            continue
        src = pin.get("src", "")
        if src in seen:
            continue
        seen.add(src)
        similarity = raw if listing is None else calibrated_similarity(raw, listing, pin, exact=exact)
        matches.append({
            "src": src,
            "url": pin.get("url", ""),
            "board": pin.get("board", "Pinterest"),
            "sim": round(similarity, 3),
            "item_type": item_type(pin),
            "exact": exact,
        })
        if len(matches) >= limit:
            break
    return matches
