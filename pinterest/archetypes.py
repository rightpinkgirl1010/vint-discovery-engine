"""Fast, conservative Pinterest section archetypes built from pin metadata.

Section names group references but are never treated as garment evidence. The
descriptors are coarse CLIP text prompts; they are discovery hints, not matches.
"""
from collections import defaultdict
import hashlib

from matching import (
    _COLOR_PATTERNS,
    _MATERIAL_PATTERNS,
    _SILHOUETTE_PATTERNS,
    _STYLE_PATTERNS,
    _extract,
    _tokens,
    item_type,
)


def _pin_signature(pin):
    category = item_type(pin)
    colors = tuple(sorted(_extract(pin, _COLOR_PATTERNS)))
    materials = tuple(sorted(_extract(pin, _MATERIAL_PATTERNS)))
    silhouettes = tuple(sorted(_extract(pin, _SILHOUETTE_PATTERNS)))
    styles = tuple(sorted(_extract(pin, _STYLE_PATTERNS)))
    known = set(colors) | set(materials) | set(silhouettes) | set(styles)
    details = tuple(sorted(_tokens(pin) - known)[:3])
    if category == "unknown" and not (colors or materials or silhouettes or styles or details):
        return None
    return category, colors, materials, silhouettes, styles, details


def _descriptor(signature):
    category, colors, materials, silhouettes, styles, details = signature
    parts = ["a product photo of a vintage"]
    parts.append(category if category != "unknown" else "fashion item")
    if colors:
        parts.append("in " + " and ".join(colors))
    if materials:
        parts.append("made of " + " and ".join(materials))
    if silhouettes:
        parts.append("with " + " and ".join(silhouettes) + " silhouette")
    if styles:
        parts.append("with a " + " and ".join(styles) + " aesthetic")
    if details:
        parts.append("with " + " ".join(details) + " details")
    return " ".join(parts)


def build_section_archetypes(pins, max_archetypes=3):
    """Return up to three evidence-derived descriptors per Pinterest section."""
    grouped = defaultdict(lambda: defaultdict(list))
    for pin in pins or []:
        if not isinstance(pin, dict):
            continue
        section = str(pin.get("section") or pin.get("board") or "Unsectioned").strip()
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
                "label": f"Archetype {index}",
                "descriptor": descriptor,
                "reference_count": len(members),
                "pin_ids": pin_ids,
            })
    return output
