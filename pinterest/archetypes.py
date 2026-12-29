"""Fast, conservative Pinterest section archetypes built from pin metadata.

Section names group references but are never treated as garment evidence.
Descriptors use normalized product attributes and curated style vocabulary;
social tags and arbitrary filename fragments are excluded.
"""
from collections import defaultdict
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
}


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


def _pin_signature(pin):
    normalized = _normalize_pin(pin)
    category = item_type(normalized)
    colors = tuple(sorted(_extract(normalized, _COLOR_PATTERNS)))
    materials = tuple(sorted(_extract(normalized, _MATERIAL_PATTERNS)))
    silhouettes = tuple(sorted(_extract(normalized, _SILHOUETTE_PATTERNS)))
    styles = tuple(sorted(
        (_extract(normalized, _STYLE_PATTERNS) | _extract(normalized, VIBE_PATTERNS)) - {"vintage", "retro"}
    ))
    if category == "unknown" and not (colors or materials or silhouettes or styles):
        return None
    return category, colors, materials, silhouettes, styles


def _descriptor(signature):
    category, colors, materials, silhouettes, styles = signature
    product = category if category != "unknown" else "fashion item"
    parts = [f"a vintage {product}"]
    if colors:
        parts.append("in " + " and ".join(colors))
    if materials:
        parts.append("made of " + " and ".join(materials))
    if silhouettes:
        parts.append("with a " + " and ".join(silhouettes) + " silhouette")
    if styles:
        parts.append("with a " + " and ".join(styles) + " aesthetic")
    return "a product photo of " + " ".join(parts)


def _label(signature):
    category, colors, materials, silhouettes, styles = signature
    parts = []
    if styles:
        parts.append(styles[0])
    if colors:
        parts.append(colors[0])
    if materials:
        parts.append(materials[0])
    if category != "unknown":
        parts.append(category)
    elif silhouettes:
        parts.append(silhouettes[0])
    return " ".join(parts[:4]) or "general style"


def build_section_archetypes(pins, max_archetypes=3):
    """Return up to three evidence-derived descriptors per Pinterest section."""
    grouped = defaultdict(lambda: defaultdict(list))
    for pin in pins or []:
        if not isinstance(pin, dict):
            continue
        raw_section = str(pin.get("section") or pin.get("board") or "Unsectioned").strip()
        section = re.sub(r"[_-]+", " ", raw_section)
        signature = _pin_signature(pin)
        if signature is not None:
            grouped[section][signature].append(pin)

    output = []
    for section in sorted(grouped, key=str.casefold):
        clusters = sorted(
            grouped[section].items(),
            key=lambda pair: (-len(pair[1]), _descriptor(pair[0]).casefold()),
        )[:max(1, int(max_archetypes or 3))]
        for index, (signature, members) in enumerate(clusters, start=1):
            descriptor = _descriptor(signature)
            pin_ids = sorted({
                str(pin.get("pin_id") or pin.get("src") or pin.get("title") or "")
                for pin in members
            } - {""})
            identity = hashlib.sha1(
                (section + "|" + descriptor + "|" + "|".join(pin_ids)).encode("utf-8")
            ).hexdigest()[:12]
            output.append({
                "id": identity,
                "section": section,
                "label": _label(signature),
                "descriptor": descriptor,
                "reference_count": len(members),
                "pin_ids": pin_ids,
            })
    return output
