"""Conservative Pinterest reference matching for resale listings.

Pinterest board and section names are organizational labels, never garment evidence.
Scores combine image-model similarity, explicit listing/reference attributes, and
shared visitor feedback. Feedback adjusts ranking; it does not train the image model.
"""
import math
import re
import unicodedata
from listing_filters import is_excluded_listing, is_excluded_reference


def _norm(value):
    return re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFKD", str(value or "")).lower()).strip()


def _safe_unit_score(value):
    try:
        num = float(value)
    except (TypeError, ValueError):
        return 0.0
    if not math.isfinite(num):
        return 0.0
    return max(0.0, min(1.0, num))


def _clean_url(value):
    url = str(value or "").strip()
    return url if url.startswith(("http://", "https://")) else ""


def _record_text(record):
    if isinstance(record, str):
        text = record
    elif not isinstance(record, dict):
        return ""
    else:
        fields = []
        for k in (
            "title", "description", "category", "subcategory", "name", "type",
            "color", "colour", "material", "fabric", "upper_material", "model", "model_name"
        ):
            val = record.get(k)
            if isinstance(val, (list, tuple)):
                joined = " ".join(str(v).strip() for v in val if v is not None and str(v).strip())
                if joined:
                    fields.append(joined)
            elif val:
                fields.append(str(val))
        aspects = record.get("item_aspects") or record.get("localizedAspects") or {}
        if isinstance(aspects, dict):
            for k, v in aspects.items():
                if isinstance(v, (list, tuple)):
                    v_str = " ".join(str(x).strip() for x in v if x is not None and str(x).strip())
                else:
                    v_str = str(v or "")
                fields.append(f"{k} {v_str}")
        elif isinstance(aspects, list):
            for a in aspects:
                if isinstance(a, dict):
                    v = a.get("value", "")
                    if isinstance(v, (list, tuple)):
                        v_str = " ".join(str(x).strip() for x in v if x is not None and str(x).strip())
                    else:
                        v_str = str(v or "")
                    fields.append(f"{a.get('name', '')} {v_str}")
        # Deliberately omit board and section: names such as "On Top" are not item types.
        text = " ".join(fields)
    text = re.sub(r"https?://\S+", " ", text)
    # Pinterest reference filenames/titles often concatenate attributes
    # (e.g. RichBrown, ShoulderBag, PrincessCut). Split those boundaries
    # before applying the same attribute vocabulary used for listings.
    text = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", text)
    text = re.sub(r"[_/\\-]+", " ", text)
    return re.sub(r"\s+", " ", text).lower().strip()


_TYPE_RULES = [
    ("handbag", r"\b(handbag|purse|pocketbook|satchel|tote|clutch|bag|bags|shoulder bag|crossbody|hobo bag|wallet)\b"),
    ("shoe", r"\b(shoe|shoes|footwear|boot|boots|heel|heels|sneaker|sneakers|loafer|loafers|mule|mules|sandal|sandals|mary jane|pump|pumps|flat|flats|wedge|wedges)\b"),
    ("jewelry", r"\b(jewelry|jewellery|necklace|bracelet|ring|earring|brooch|pendant)\b"),
    ("outerwear", r"\b(coat|trench|pea coat|overcoat|jacket|bomber|windbreaker|parka|blazer|sport coat|puffer|ponchos?|vests?|robes?)\b"),
    ("knitwear", r"\b(cardigan|sweater|jumper|knitwear|grandpa sweater|pullovers?)\b"),
    ("hoodie", r"\b(hoodie|sweatshirt)\b"),
    ("dress", r"\b(shirt dress|shirtdress|gown)\b|\bdress\b(?!\s+shirt)"),
    ("shirt", r"\b(dress shirt|t shirt|tee|shirt|blouse|top|button down|button front|polo|tank top|tank|rugby shirt)\b"),
    ("pants", r"\b(pants|trousers|jeans|slacks|leggings|shorts)\b"),
    ("skirt", r"\b(skirt|petticoats?)\b"),
    ("suit", r"\bsuits?\b"),
    ("jumpsuit", r"\b(jumpsuit|playsuit|romper|coveralls?)\b"),
    ("scarf", r"\b(scarf|scarves|shawl)\b"),
    ("belt", r"\b(belt|belts)\b"),
    ("hat", r"\b(hat|hats|cap|beanie)\b"),
]


_COMPOUNDS = [
    (r"shoulder ?bags?", "shoulder bag"),
    (r"trenchcoats?", "trench coat"),
    (r"puffercoats?", "puffer coat"),
    (r"(grandpa)?(sweater|swaeter)s?", "sweater"),
    (r"(leather)?j(?:e)?ackets?", "jacket"),
    (r"workshoes?|tennis ?shoes|tenisshoes", "shoes"),
    (r"ankleboots?|heeledboots", "boots"),
    (r"kittenheels|stilettos?|slingbacks?", "heels"),
    (r"wristlets?", "handbag"),
    (r"miniskirts?", "mini skirt"),
    (r"midiskirts?", "midi skirt"),
    (r"maxiskirts?", "maxi skirt"),
    (r"crossbodys?|crossbodybags?", "crossbody"),
    (r"totebags?", "tote"),
    (r"combatboots?|chelseaboots?|kneehighboots?|ridingboots?", "boots"),
    (r"balletflats?", "flats"),
    (r"maryjanes?", "mary jane"),
    (r"cardigans?", "cardigan"),
    (r"slipdress(?:es)?", "dress"),
    (r"minidress(?:es)?", "dress"),
    (r"maxidress(?:es)?", "dress"),
]


def item_type(record):
    text = re.sub(r"[_/\\-]+", " ", _record_text(record))
    text = re.sub(r"\bo ring\b|\bring spun\b", " ", text)
    text = re.sub(r"\bboot cut\b", "bootcut", text)
    for pattern, replacement in _COMPOUNDS:
        text = re.sub(r"\b(?:" + pattern + r")\b", replacement, text)
    for kind, pattern in _TYPE_RULES:
        if re.search(pattern, text):
            return kind
    return "unknown"


_SECTION_TYPES = {"bags baby": "handbag", "twinkle toes": "shoe"}


def pin_type(pin):
    kind = item_type(pin)
    if kind != "unknown" or not isinstance(pin, dict):
        return kind
    return _SECTION_TYPES.get(_norm(pin.get("section")), "unknown")


_COLOR_PATTERNS = {
    "black": r"\b(black|jet black)\b",
    "white": r"\b(white|ivory|off white)\b",
    "cream": r"\b(cream|ecru)\b",
    "brown": r"\b(brown|chocolate|espresso|cognac|taupe|mahogany|caramel)\b",
    "tan": r"\b(tan|camel|beige|khaki)\b",
    "red": r"\b(red|burgundy|maroon|wine|oxblood|crimson)\b",
    "pink": r"\b(pink|rose|blush|magenta)\b",
    "orange": r"\b(orange|rust|terracotta)\b",
    "yellow": r"\b(yellow|mustard)\b",
    "green": r"\b(green|olive|sage|emerald)\b",
    "blue": r"\b(blue|navy|teal|turquoise|cobalt|indigo)\b",
    "purple": r"\b(purple|violet|lavender|plum)\b",
    "gray": r"\b(gray|grey|heather grey|charcoal|silver)\b",
}


_MATERIAL_PATTERNS = {
    "knit": r"\b(knit|knitted|knitting|chunky knit|cable knit|rib knit)\b",
    "leather": r"\b(leather|genuine leather)\b",
    "faux leather": r"\b(faux leather|vegan leather|pleather)\b",
    "suede": r"\b(suede)\b",
    "corduroy": r"\b(corduroy|cord)\b",
    "denim": r"\b(denim)\b",
    "wool": r"\b(wool|cashmere|mohair|angora)\b",
    "cotton": r"\b(cotton)\b",
    "silk": r"\b(silk)\b",
    "velvet": r"\b(velvet)\b",
    "satin": r"\b(satin)\b",
    "lace": r"\b(lace)\b",
    "crochet": r"\b(crochet|crocheted)\b",
    "fur": r"\b(fur|faux fur|faux-fur|shearling)\b",
    "nylon": r"\b(nylon)\b",
    "polyester": r"\b(polyester)\b",
    "linen": r"\b(linen)\b",
    "chiffon": r"\b(chiffon)\b",
    "flannel": r"\b(flannel)\b",
    "tweed": r"\b(tweed)\b",
    "mesh": r"\b(mesh)\b",
    "fleece": r"\b(fleece)\b",
    "chambray": r"\b(chambray)\b",
}


_SILHOUETTE_PATTERNS = {
    "oversized": r"\b(oversized|oversize|slouchy|relaxed fit)\b",
    "cropped": r"\b(cropped|crop)\b",
    "fitted": r"\b(fitted|slim fit|bodycon|tailored)\b",
    "boxy": r"\b(boxy|square cut)\b",
    "longline": r"\b(longline|long line|duster|ankle length|floor length)\b",
    "a-line": r"\b(a line|princess cut)\b",
    "wide leg": r"\b(wide leg|palazzo)\b",
    "flare": r"\b(flared|flare|bell bottom|bootcut)\b",
    "mini": r"\b(mini)\b",
    "midi": r"\b(midi)\b",
    "maxi": r"\b(maxi)\b",
    "double breasted": r"\b(double breasted)\b",
    "single breasted": r"\b(single breasted)\b",
    "puffer": r"\b(puffer|quilted)\b",
    "wrap": r"\b(wrap|wraparound)\b",
    "bell sleeve": r"\b(bell sleeve|bell sleeves)\b",
}


_PATTERN_PATTERNS = {
    "plaid": r"\b(plaid|tartan|checkered|checked)\b",
    "stripe": r"\b(stripe|striped|pinstripe)\b",
    "floral": r"\b(floral|flower print|botanical)\b",
    "animal print": r"\b(animal print|leopard|zebra|snake print|snakeskin)\b",
    "paisley": r"\b(paisley)\b",
    "polka dot": r"\b(polka dot|polka-dot|polka dots)\b",
    "houndstooth": r"\b(houndstooth)\b",
    "argyle": r"\b(argyle)\b",
    "geometric": r"\b(geometric)\b",
}
 
_STYLE_PATTERNS = {
    "y2k": r"\b(y2k|early 2000s)\b",
    "goth": r"\b(goth|gothic|dark romantic)\b",
    "boho": r"\b(boho|bohemian)\b",
    "grunge": r"\b(grunge)\b",
    "punk": r"\b(punk)\b",
    "western": r"\b(western|cowboy)\b",
    "preppy": r"\b(preppy|ivy league)\b",
    "minimalist": r"\b(minimalist|minimal)\b",
    "vintage": r"\b(vintage|retro|antique)\b",
}


def _extract(record, patterns):
    text = _norm(_record_text(record))
    if patterns is _MATERIAL_PATTERNS:
        text = re.sub(r"\b(faux|vegan) leather\b", "pleather", text)
    return {name for name, pattern in patterns.items() if re.search(pattern, text)}


_NON_IDENTITY = set("""
vintage retro y2k 90s 80s 70s new used rare authentic style fashion women woman
mens men unisex black white brown tan beige red blue green pink purple yellow
orange gray grey silver gold cream leather suede canvas denim cotton wool silk
nylon polyester fabric metal plastic small medium large handbag purse bag shoe
shoes boot boots coat jacket pants jeans dress shirt top skirt scarf sweater
blazer hoodie sandal sneaker heel wallet crossbody shoulder tote
""".split())


def _tokens(record):
    text = _norm(_record_text(record))
    return {token for token in re.findall(r"[a-z0-9]{3,}", text) if token not in _NON_IDENTITY}


def _field(record, names):
    if not isinstance(record, dict):
        return ""
    for name in names:
        if record.get(name):
            return _norm(record[name])
    aspects = record.get("item_aspects") or record.get("localizedAspects") or {}
    if isinstance(aspects, dict):
        normalized = {_norm(k).replace(" ", "_"): v for k, v in aspects.items()}
        for name in names:
            if normalized.get(name):
                return _norm(normalized[name])
    elif isinstance(aspects, list):
        normalized = {}
        for item in aspects:
            if isinstance(item, dict) and item.get("name"):
                normalized[_norm(item["name"]).replace(" ", "_")] = item.get("value", "")
        for name in names:
            if normalized.get(name):
                return _norm(normalized[name])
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
    if left_brand and not right_brand and not set(brand.split()).issubset(right_tokens):
        return False
    if right_brand and not left_brand and not set(brand.split()).issubset(left_tokens):
        return False
    return bool((left_tokens & right_tokens) - set(brand.split()))


def _feature_state(listing, pin, patterns):
    left, right = _extract(listing, patterns), _extract(pin, patterns)
    if not left or not right:
        return "unknown"
    overlap = len(left & right) / len(left | right)
    return "match" if overlap >= 0.5 else "conflict"


def _evidence(listing, pin):
    return {
        "color": _feature_state(listing, pin, _COLOR_PATTERNS),
        "material": _feature_state(listing, pin, _MATERIAL_PATTERNS),
        "silhouette": _feature_state(listing, pin, _SILHOUETTE_PATTERNS),
        "style": _feature_state(listing, pin, _STYLE_PATTERNS),
        "pattern": _feature_state(listing, pin, _PATTERN_PATTERNS),
    }


def _evidence_summary(evidence, identity=False, brand_conflict=False):
    parts = []
    if identity:
        parts.append("Brand/model details agree")
    elif brand_conflict:
        parts.append("Different brands")
    for feature in ("color", "material", "silhouette", "pattern", "style"):
        state = evidence[feature]
        if state == "match":
            parts.append({"color": "color overlap", "material": "fabric/material overlap",
                          "silhouette": "silhouette overlap", "pattern": "pattern overlap",
                          "style": "style overlap"}[feature])
        elif state == "conflict":
            parts.append({"color": "color conflict", "material": "fabric/material conflict",
                          "silhouette": "silhouette conflict", "pattern": "pattern conflict",
                          "style": "style mismatch"}[feature])
    return " · ".join(parts) if parts else "Image resemblance only; listing attributes do not confirm a match"


def _score_details(raw_score, listing, pin, exact=False):
    raw = _safe_unit_score(raw_score)
    breakdown = {
        "base_visual": round(0.36 + raw * 0.43, 4),
        "corroboration_count": 0,
        "identity_bonus": False,
        "brand_conflict": False,
        "cap_applied": None,
    }
    if is_excluded_listing(listing) or is_excluded_reference(pin):
        breakdown["base_visual"] = 0.0
        breakdown["cap_applied"] = "excluded"
        return 0.0, breakdown
    if exact:
        score = min(0.60, raw)
        breakdown["base_visual"] = round(raw, 4)
        if raw > 0.60:
            breakdown["cap_applied"] = "exact_reuse"
        return score, breakdown
    listing_type, reference_type = item_type(listing), pin_type(pin)
    if listing_type == "unknown" or reference_type == "unknown" or listing_type != reference_type:
        score = min(0.25, raw * 0.25)
        breakdown["base_visual"] = round(raw * 0.25, 4)
        breakdown["cap_applied"] = "type_mismatch"
        return score, breakdown

    evidence = _evidence(listing, pin)
    left_brand, right_brand = _brand(listing, pin)
    brand_conflict = bool(left_brand and right_brand and left_brand != right_brand)
    identity = _identity_evidence(listing, pin)

    # Keep the image model as the base signal, but do not turn raw similarity
    # into a high match score without corroborating item attributes.
    score = 0.36 + raw * 0.43
    if evidence["color"] == "match":
        score += 0.035
    elif evidence["color"] == "conflict":
        score *= 0.72
    if evidence["material"] == "match":
        score += 0.035
    elif evidence["material"] == "conflict":
        score *= 0.72
    if evidence["silhouette"] == "match":
        score += 0.025
    elif evidence["silhouette"] == "conflict":
        score *= 0.78
    if evidence["pattern"] == "match":
        score += 0.025
    elif evidence["pattern"] == "conflict":
        score *= 0.94
    if evidence["style"] == "match":
        score += 0.008  # vibe is deliberately a minor signal
    elif evidence["style"] == "conflict":
        score *= 0.97
    if brand_conflict:
        score *= 0.82  # brand is secondary to visual properties
    corroboration = sum(evidence[k] == "match" for k in ("color", "material", "silhouette", "pattern"))
    breakdown["corroboration_count"] = corroboration
    breakdown["brand_conflict"] = brand_conflict
    if not identity and corroboration == 0:
        if score > 0.62:
            breakdown["cap_applied"] = "no_corroboration"
        score = min(score, 0.62)
    if identity and raw >= 0.78 and corroboration >= 1 and not brand_conflict:
        boosted = min(0.94, 0.87 + (raw - 0.78) * 0.30)
        if boosted > score:
            breakdown["identity_bonus"] = True
            score = boosted
    if score > 0.94:
        breakdown["cap_applied"] = "max_score"
    final_score = round(max(0.0, min(0.94, score)), 4)
    return final_score, breakdown


def calibrated_similarity(raw_score, listing, pin, exact=False):
    score, _ = _score_details(raw_score, listing, pin, exact=exact)
    return score


def _feedback_adjustment(listing_key, pin_src, feedback):
    """Return a conservative preference adjustment from shared visitor feedback."""
    if not isinstance(feedback, dict):
        return 0.0, []
    overall = feedback.get("overall", {}).get(str(listing_key), {})
    label = overall.get("label") if isinstance(overall, dict) else None
    delta = {"Not interested": -0.24, "Strong match": 0.035,
             "Exact match": 0.055, "Original identified": 0.045}.get(label, 0.0)
    detail = feedback.get("dimensions", {}).get(str(listing_key) + "||" + str(pin_src or ""), {})
    wrong = detail.get("wrong", []) if isinstance(detail, dict) else []
    if isinstance(wrong, dict):
        wrong = [key for key, value in wrong.items() if value]
    if not isinstance(wrong, (list, tuple, set)):
        wrong = []
    wrong = [str(x) for x in wrong if str(x) in {"type", "color", "material", "silhouette", "style", "pattern"}]
    for dimension in wrong:
        delta -= 0.18 if dimension == "type" else 0.055
    return delta, wrong


def rank_pin_matches(scores, pins, limit=5, threshold=0.0, listing=None, exact_indices=None, feedback=None, listing_key=None, auxiliary_scores=None):
    if limit <= 0:
        return []
    reused_indices = set(exact_indices or ())
    ranked = []
    for index, score in enumerate(scores):
        if index >= len(pins):
            continue
        pin = pins[index]
        if not isinstance(pin, dict):
            continue
        if is_excluded_listing(listing) or is_excluded_reference(pin):
            continue
        model_raw = _safe_unit_score(score)
        auxiliary_raw = (
            _safe_unit_score(auxiliary_scores[index])
            if auxiliary_scores is not None and index < len(auxiliary_scores)
            else model_raw
        )
        # Keep the configured image model as the primary signal; the independent descriptor is a restrained reranker.
        raw = round(0.90 * model_raw + 0.10 * auxiliary_raw, 6)
        reused = index in reused_indices
        if model_raw < threshold and not reused:
            continue
        if listing is not None and not reused:
            left_type, right_type = item_type(listing), pin_type(pin)
            if left_type == "unknown" or right_type == "unknown" or left_type != right_type:
                continue
            if model_raw < 0.25:
                continue
        if listing is None:
            similarity, breakdown = raw, {
                "base_visual": round(raw, 4),
                "corroboration_count": 0,
                "identity_bonus": False,
                "brand_conflict": False,
                "cap_applied": None,
            }
        else:
            similarity, breakdown = _score_details(raw, listing, pin, exact=reused)
        breakdown["primary_model_similarity"] = round(model_raw, 4)
        breakdown["auxiliary_visual_similarity"] = round(auxiliary_raw, 4)
        breakdown["visual_fusion"] = "90% primary image model + 10% color/edge"
        if feedback and listing is not None:
            key = listing_key or (listing.get("id") if isinstance(listing, dict) else "")
            adjustment, wrong_dimensions = _feedback_adjustment(key, pin.get("src"), feedback)
            if adjustment or wrong_dimensions:
                similarity = round(max(0.0, min(0.94, similarity + adjustment)), 4)
                breakdown["visitor_feedback_adjustment"] = round(adjustment, 4)
                breakdown["visitor_marked_wrong"] = wrong_dimensions
        ranked.append((similarity, model_raw, auxiliary_raw, index, reused, breakdown))
    ranked.sort(key=lambda item: (-item[0], -item[1], -item[2]))
    matches, seen = [], set()
    for similarity, raw, auxiliary_raw, index, reused, breakdown in ranked:
        pin = pins[index]
        src = str(pin.get("src") or "").strip()
        if src in seen:
            continue
        seen.add(src)
        left_brand, right_brand = _brand(listing, pin)
        conflict = bool(left_brand and right_brand and left_brand != right_brand)
        identity = bool(listing is not None and _identity_evidence(listing, pin))
        evidence = _evidence(listing, pin) if listing is not None else {}
        corroboration_count = breakdown["corroboration_count"]
        matches.append({
            "src": src,
            "url": _clean_url(pin.get("url")),
            "board": str(pin.get("board") or "Pinterest").strip(),
            "section": str(pin.get("section") or "").strip(),
            "title": str(pin.get("title") or "").strip(),
            "sim": round(similarity, 3), "raw_sim": round(raw, 3),
            "auxiliary_visual_similarity": round(auxiliary_raw, 3),
            "item_type": pin_type(pin), "listing_type": item_type(listing) if listing is not None else "unknown",
            "exact": False, "image_reuse_warning": reused, "same_model_evidence": identity,
            "evidence": evidence,
            "corroboration_count": corroboration_count,
            "score_breakdown": breakdown,
            # One weak attribute match is not enough. Accept two independent
            # attribute matches, strong same-model evidence, or one attribute
            # corroborated by a strong raw image score. Brand conflicts and
            # reused photos never qualify as genuine Pinterest matches.
            "qualified_visual_match": bool(
                not reused and not conflict and (
                    corroboration_count >= 2
                    or (identity and raw >= 0.78)
                    or (corroboration_count >= 1 and raw >= 0.65)
                )
            ),
            "match_reason": _evidence_summary(evidence, identity, conflict)
                if listing is not None else "Image resemblance · listing details unavailable",
        })
        if len(matches) >= limit:
            break
    return matches
