"""Aggregate Pinterest reference pins into 2-3 section-level style archetypes.

Section names are grouping labels only. Product categories, colors, materials,
silhouettes and aesthetic cues are extracted from each pin's own metadata.
"""
from collections import Counter, defaultdict
import hashlib
import re

from matching import (
    _COLOR_PATTERNS,
    _MATERIAL_PATTERNS,
    _SILHOUETTE_PATTERNS,
    _STYLE_PATTERNS,
    _extract,
    item_type,
)


VIBE_PATTERNS = {
    "whimsigoth": r"\b(whimsigoth|whimsy goth)\b",
    "fairy": r"\b(fairy|fairycore|fairy core)\b",
    "coquette": r"\b(coquette|coquettecore)\b",
    "cottagecore": r"\b(cottagecore|cottage core)\b",
    "dark academia": r"\b(dark academia)\b",
    "romantic": r"\b(romantic|romantic goth)\b",
    "balletcore": r"\b(balletcore|ballet core)\b",
    "alternative": r"\b(alternative|alt fashion)\b",
    "maximalist": r"\b(maximalist|maximalism)\b",
    "glam": r"\b(glam|glamour|glamorous)\b",
    "grunge": r"\b(grunge|grungecore)\b",
    "goth": r"\b(goth|gothic)\b",
    "boho": r"\b(boho|bohemian)\b",
    "punk": r"\b(punk|punk rock)\b",
    "western": r"\b(western|cowboy)\b",
    "preppy": r"\b(preppy|preppie)\b",
    "y2k": r"\b(y2k|2000s|early 2000s)\b",
}

DETAIL_PATTERNS = {
    "bow": r"\b(bow|bows)\b",
    "ruffle": r"\b(ruffle|ruffled|frill|frilled)\b",
    "pleated": r"\b(pleat|pleated|pleats)\b",
    "fringe": r"\b(fringe|fringed)\b",
    "distressed": r"\b(distressed|ripped|shredded|worn)\b",
    "studs": r"\b(stud|studded|spiked|spikes)\b",
    "rhinestone": r"\b(rhinestone|rhinestones|crystal)\b",
    "sequin": r"\b(sequin|sequins|sequinned)\b",
    "metallic": r"\b(metallic|chrome|silver-tone|gold-tone)\b",
    "lace trim": r"\b(lace trim|lace-trim)\b",
}

VIBE_PRIORITY = (
    "whimsigoth", "dark academia", "goth", "grunge", "punk",
    "coquette", "fairy", "balletcore", "romantic", "boho",
    "western", "preppy", "y2k", "glam", "cottagecore",
    "alternative", "maximalist",
)


def _normalize_pin(pin):
    normalized = dict(pin)
    for field in ("title", "description", "category", "subcategory", "name", "type"):
        value = str(normalized.get(field) or "")
        value = re.sub(r"https?://\S+", " ", value)
        value = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", value)
        value = re.sub(r"[_/\\-]+", " ", value)
        value = re.sub(r"\s+", " ", value).strip()
        normalized[field] = value
    return normalized


def _features(pin):
    normalized = _normalize_pin(pin)
    category = item_type(normalized)
    colors = _extract(normalized, _COLOR_PATTERNS)
    materials = _extract(normalized, _MATERIAL_PATTERNS)
    silhouettes = _extract(normalized, _SILHOUETTE_PATTERNS)
    explicit_styles = (
        _extract(normalized, _STYLE_PATTERNS)
        | _extract(normalized, VIBE_PATTERNS)
    ) - {"vintage", "retro"}
    details = _extract(normalized, DETAIL_PATTERNS)
    if category == "unknown" and not (colors or materials or silhouettes or explicit_styles or details):
        return None
    vibe = _infer_vibe(colors, materials, silhouettes, explicit_styles, details)
    category_key = category if category != "unknown" else (
        sorted(materials)[0] if materials else
        sorted(colors)[0] if colors else "fashion item"
    )
    return {
        "category": category,
        "category_key": category_key,
        "colors": set(colors),
        "materials": set(materials),
        "silhouettes": set(silhouettes),
        "styles": set(explicit_styles),
        "details": set(details),
        "vibe": vibe,
    }


def _infer_vibe(colors, materials, silhouettes, styles, details):
    explicit = set(styles)
    for vibe in VIBE_PRIORITY:
        if vibe in explicit:
            return vibe
    dark = {"black", "burgundy", "wine", "red", "charcoal", "gray", "grey"}
    light = {"pink", "white", "cream", "ivory", "pastel", "blush"}
    earth = {"brown", "tan", "beige", "cream", "olive", "rust", "camel"}
    if colors & dark and materials & {"lace", "velvet", "satin", "silk"}:
        return "dark romantic"
    if colors & light and (materials & {"lace", "satin", "silk", "chiffon"} or details & {"bow", "ruffle"}):
        return "romantic coquette"
    if colors & dark and materials & {"leather", "denim", "flannel"} and (
        silhouettes & {"oversized", "relaxed"} or details & {"distressed", "studs"}
    ):
        return "alt grunge"
    if colors & earth and (materials & {"suede", "crochet", "linen", "wool"} or details & {"fringe"}):
        return "boho"
    if materials & {"sequin", "rhinestone", "metallic"} or details & {"rhinestone", "sequin", "metallic"}:
        return "glam y2k"
    if materials & {"denim", "flannel"} and silhouettes & {"oversized", "relaxed"}:
        return "90s casual"
    if materials & {"leather"} and colors & earth:
        return "western vintage"
    return " ".join(sorted(explicit)) if explicit else (
        "classic " + (sorted(materials)[0] if materials else
                      sorted(colors)[0] if colors else "vintage")
    )


def _aggregate(members):
    categories = Counter(x["category"] for x in members if x["category"] != "unknown")
    colors = Counter(value for x in members for value in x["colors"])
    materials = Counter(value for x in members for value in x["materials"])
    silhouettes = Counter(value for x in members for value in x["silhouettes"])
    details = Counter(value for x in members for value in x["details"])
    category = categories.most_common(1)[0][0] if categories else "fashion item"
    return {
        "category": category,
        "colors": [x for x, _ in colors.most_common(2)],
        "materials": [x for x, _ in materials.most_common(2)],
        "silhouettes": [x for x, _ in silhouettes.most_common(1)],
        "details": [x for x, _ in details.most_common(2)],
    }


def _describe(vibe, aggregate):
    parts = [f"a vintage {aggregate['category']} product photo"]
    if aggregate["colors"]:
        parts.append("in " + " and ".join(aggregate["colors"]))
    if aggregate["materials"]:
        parts.append("featuring " + " and ".join(aggregate["materials"]))
    if aggregate["silhouettes"]:
        parts.append("with a " + aggregate["silhouettes"][0] + " silhouette")
    if aggregate["details"]:
        parts.append("with " + " and ".join(aggregate["details"]) + " details")
    parts.append("styled in a " + vibe + " aesthetic")
    return ", ".join(parts)


def build_section_archetypes(pins, max_archetypes=3):
    """Aggregate pins into up to three style archetypes for each Pinterest section."""
    grouped = defaultdict(lambda: defaultdict(list))
    for pin in pins or []:
        if not isinstance(pin, dict):
            continue
        raw_section = str(pin.get("section") or pin.get("board") or "Unsectioned").strip()
        section = re.sub(r"[_-]+", " ", raw_section)
        features = _features(pin)
        if not features:
            continue
        key = (features["vibe"], features["category_key"])
        grouped[section][key].append((pin, features))

    output = []
    for section in sorted(grouped, key=str.casefold):
        clusters = sorted(
            grouped[section].items(),
            key=lambda pair: (-len(pair[1]), pair[0][0].casefold(), pair[0][1].casefold()),
        )[:max(1, int(max_archetypes or 3))]
        for vibe, category_key in (key for key, _ in clusters):
            pass
        for index, (key, records) in enumerate(clusters, start=1):
            vibe, _ = key
            members = [features for _, features in records]
            aggregate = _aggregate(members)
            descriptor = _describe(vibe, aggregate)
            label_parts = [vibe]
            if aggregate["colors"]:
                label_parts.append(aggregate["colors"][0])
            if aggregate["materials"]:
                label_parts.append(aggregate["materials"][0])
            if aggregate["category"] != "fashion item":
                label_parts.append(aggregate["category"])
            label = " ".join(label_parts[:4])
            pin_ids = sorted({
                str(pin.get("pin_id") or pin.get("src") or pin.get("title") or "")
                for pin, _ in records
            } - {""})
            identity = hashlib.sha1(
                (section + "|" + descriptor + "|" + "|".join(pin_ids)).encode("utf-8")
            ).hexdigest()[:12]
            output.append({
                "id": identity,
                "section": section,
                "label": label,
                "vibe": vibe,
                "descriptor": descriptor,
                "reference_count": len(records),
                "pin_ids": pin_ids,
            })
    return output
