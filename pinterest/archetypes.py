"""Aggregate Pinterest reference pins into 2-3 section-level style archetypes.

Section names are grouping labels only. Product categories, colors, materials,
silhouettes and aesthetic cues are extracted from each pin's own metadata.
"""
from collections import Counter, defaultdict

import numpy as np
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


VISUAL_TAG_PROMPTS = [
    ("colors", "black", "a predominantly black fashion outfit", 0.21),
    ("colors", "chocolate brown", "a chocolate brown fashion outfit", 0.21),
    ("colors", "burgundy", "a burgundy fashion outfit", 0.21),
    ("colors", "cream", "a cream or ivory fashion outfit", 0.21),
    ("colors", "olive", "an olive green fashion outfit", 0.21),
    ("colors", "tan", "a tan or camel fashion outfit", 0.21),
    ("colors", "charcoal", "a charcoal grey fashion outfit", 0.21),
    ("colors", "red", "a red fashion outfit", 0.21),
    ("materials", "leather", "a fashion outfit featuring leather", 0.22),
    ("materials", "suede", "a fashion outfit featuring suede", 0.22),
    ("materials", "denim", "a denim fashion outfit", 0.22),
    ("materials", "velvet", "a velvet fashion outfit", 0.22),
    ("materials", "lace", "a lace fashion outfit", 0.22),
    ("materials", "satin", "a satin fashion outfit", 0.22),
    ("materials", "faux fur", "a fashion outfit featuring faux fur", 0.22),
    ("materials", "tweed", "a tweed fashion outfit", 0.22),
    ("materials", "canvas", "a canvas utilitarian fashion outfit", 0.22),
    ("materials", "knit", "a knitwear fashion outfit", 0.22),
    ("silhouettes", "oversized", "an oversized loose fashion silhouette", 0.22),
    ("silhouettes", "slouchy", "a relaxed slouchy fashion silhouette", 0.22),
    ("silhouettes", "fitted", "a fitted close to body fashion silhouette", 0.22),
    ("silhouettes", "mini", "a mini length fashion silhouette", 0.22),
    ("silhouettes", "maxi", "a maxi length fashion silhouette", 0.22),
    ("silhouettes", "baggy", "a baggy loose fit fashion silhouette", 0.22),
    ("styles", "goth", "a gothic fashion outfit", 0.22),
    ("styles", "grunge", "a grunge fashion outfit", 0.22),
    ("styles", "boho", "a bohemian fashion outfit", 0.22),
    ("styles", "western", "a western fashion outfit", 0.22),
    ("styles", "y2k", "an early 2000s Y2K fashion outfit", 0.22),
    ("styles", "coquette", "a coquette fashion outfit", 0.22),
    ("styles", "punk", "a punk fashion outfit", 0.22),
    ("styles", "whimsigoth", "a whimsigoth fashion outfit", 0.22),
    ("styles", "dark academia", "a dark academia fashion outfit", 0.22),
    ("styles", "romantic", "a romantic fashion outfit", 0.22),
    ("styles", "maximalist", "a maximalist fashion outfit", 0.22),
    ("details", "buckle", "a fashion outfit with prominent buckle hardware", 0.23),
    ("details", "studs", "a studded fashion outfit", 0.23),
    ("details", "fringe", "a fashion outfit with fringe details", 0.23),
    ("details", "contrast stitching", "a garment with visible contrast stitching", 0.23),
    ("details", "multi-pocket", "a utilitarian multi pocket fashion outfit", 0.23),
    ("details", "chain hardware", "a fashion outfit with chain hardware", 0.23),
    ("details", "patchwork", "a patchwork fashion outfit", 0.23),
    ("details", "embroidery", "an embroidered fashion outfit", 0.23),
    ("details", "ruffle", "a fashion outfit with ruffle details", 0.23),
    ("details", "bow", "a fashion outfit with bow details", 0.23),
    ("details", "metallic", "a metallic fashion outfit", 0.23),
    ("details", "sequin", "a sequin fashion outfit", 0.23),
    ("details", "d-ring", "a fashion outfit with D ring hardware", 0.23),
    ("details", "lace trim", "a fashion outfit with lace trim", 0.23),
]


def apply_visual_tag_scores(pins, similarities):
    """Attach conservative CLIP text-prompt tags to each Pinterest reference."""
    scores = np.asarray(similarities, dtype=np.float32)
    if scores.ndim != 2 or scores.shape[0] != len(pins) or scores.shape[1] != len(VISUAL_TAG_PROMPTS):
        raise ValueError("Visual tag score matrix does not match the reference/prompt dimensions")
    groups = {}
    for index, (group, label, _prompt, threshold) in enumerate(VISUAL_TAG_PROMPTS):
        groups.setdefault(group, []).append((index, label, threshold))
    for row_index, pin in enumerate(pins):
        tags = []
        for choices in groups.values():
            best_index, best_label, threshold = max(
                choices, key=lambda choice: float(scores[row_index, choice[0]])
            )
            if float(scores[row_index, best_index]) >= threshold:
                tags.append(best_label)
        pin["visual_tags"] = tags
        if tags:
            existing = str(pin.get("description") or "").strip()
            pin["description"] = (existing + " Visual image analysis tags: " + ", ".join(tags)).strip()
            pin["_visual_only"] = False
        elif pin.get("_visual_only"):
            pin["description"] = "Visual-only Pinterest reference image"
    return pins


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
    "metallic": r"\b(metallic|chrome|silver tone|gold tone)\b",
    "lace trim": r"\b(lace trim)\b",
    "buckle": r"\b(buckle|buckles)\b",
    "chain hardware": r"\b(chain strap|chain hardware|chain link)\b",
    "contrast stitching": r"\b(contrast stitch|contrast stitching|contraststitch)\b",
    "multi-pocket": r"\b(multi pocket|multi-pocket|multiple pockets|utility pocket|cargo pocket)\b",
    "d-ring": r"\b(d.?ring|d ring hardware)\b",
    "grommet": r"\b(grommet|eyelet)\b",
    "zipper": r"\b(zipper|zippered|zip closure)\b",
    "patchwork": r"\b(patchwork)\b",
    "embroidery": r"\b(embroidered|embroidery)\b",
}

EXTRA_MATERIAL_PATTERNS = {
    "chiffon": r"\bchiffon\b",
    "linen": r"\blinen\b",
    "flannel": r"\bflannel\b",
}

VIBE_PRIORITY = (
    "whimsigoth", "dark academia", "goth", "grunge", "punk",
    "coquette", "fairy", "balletcore", "romantic", "boho",
    "western", "preppy", "y2k", "glam", "cottagecore",
    "alternative", "maximalist",
)


def _normalize_pin(pin):
    normalized = dict(pin)
    for field in (
        "title", "description", "category", "subcategory", "name", "type",
        "color", "colour", "material", "fabric", "upper_material", "model", "model_name",
    ):
        value = str(normalized.get(field) or "")
        value = re.sub(r"https?://\S+", " ", value)
        value = re.sub(r"\bY2K(?=[A-Z][a-z])", "Y2K ", value)
        value = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", value)
        value = re.sub(r"(?<=[0-9])(?=[A-Z][a-z])", " ", value)
        value = re.sub(r"[_/\\-]+", " ", value)
        value = re.sub(r"\s+", " ", value).strip().lower()
        normalized[field] = value
    return normalized


def _normalize_section(pin):
    raw_section = str(pin.get("section") or pin.get("board") or "Unsectioned").strip()
    return re.sub(r"\s+", " ", re.sub(r"[_-]+", " ", raw_section)).strip() or "Unsectioned"


def _features(pin):
    normalized = _normalize_pin(pin)
    category = item_type(normalized)
    colors = _extract(normalized, _COLOR_PATTERNS)
    materials = _extract(normalized, _MATERIAL_PATTERNS) | _extract(normalized, EXTRA_MATERIAL_PATTERNS)
    silhouettes = _extract(normalized, _SILHOUETTE_PATTERNS)
    explicit_styles = (
        _extract(normalized, _STYLE_PATTERNS)
        | _extract(normalized, VIBE_PATTERNS)
    ) - {"vintage", "retro"}
    details = _extract(normalized, DETAIL_PATTERNS)
    if category == "unknown" and not (colors or materials or silhouettes or explicit_styles or details):
        if not pin.get("_visual_only"):
            return None
    vibe = _infer_vibe(colors, materials, silhouettes, explicit_styles, details)
    return {
        "category": category,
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
    return " ".join(sorted(explicit)) if explicit else "classic vintage"


def _aggregate(members):
    categories = Counter(x["category"] for x in members if x["category"] != "unknown")
    colors = Counter(value for x in members for value in x["colors"])
    materials = Counter(value for x in members for value in x["materials"])
    silhouettes = Counter(value for x in members for value in x["silhouettes"])
    details = Counter(value for x in members for value in x["details"])
    top_category, top_count = categories.most_common(1)[0] if categories else ("fashion item", 0)
    category = top_category if top_count / max(1, len(members)) >= 0.5 else "fashion items"
    return {
        "category": category,
        "colors": [x for x, _ in colors.most_common(2)],
        "materials": [x for x, _ in materials.most_common(2)],
        "silhouettes": [x for x, _ in silhouettes.most_common(1)],
        "details": [x for x, _ in details.most_common(2)],
    }


def _describe(vibe, aggregate):
    product = aggregate["category"]
    parts = ["a vintage fashion product photo" if product == "fashion items" else f"a vintage {product} product photo"]
    vibe_words = set(vibe.split())
    colors = [value for value in aggregate["colors"] if value not in vibe_words]
    materials = [value for value in aggregate["materials"] if value not in vibe_words]
    if colors:
        parts.append("in " + " and ".join(colors))
    if materials:
        parts.append("featuring " + " and ".join(materials))
    if aggregate["silhouettes"]:
        parts.append("with a " + aggregate["silhouettes"][0] + " silhouette")
    if aggregate["details"]:
        parts.append("with " + " and ".join(aggregate["details"]) + " details")
    parts.append("styled in a " + vibe + " aesthetic")
    return ", ".join(parts)


def _normalized_centroid(vectors):
    mean = np.asarray(vectors, dtype=np.float32).mean(axis=0)
    norm = float(np.linalg.norm(mean))
    return mean / norm if norm else mean


def _cluster_vectors(vectors, count, iterations=20):
    vectors = np.asarray(vectors, dtype=np.float32)
    vectors = vectors / np.maximum(np.linalg.norm(vectors, axis=1, keepdims=True), 1e-12)
    count = max(1, min(int(count), len(vectors)))
    chosen = [0]
    while len(chosen) < count:
        similarity = vectors @ vectors[chosen].T
        nearest = similarity.max(axis=1)
        nearest[chosen] = 1.0
        chosen.append(int(np.argmin(nearest)))
    centers = vectors[chosen].copy()
    labels = np.zeros(len(vectors), dtype=np.int32)
    for _ in range(iterations):
        labels = (vectors @ centers.T).argmax(axis=1)
        updated = centers.copy()
        for index in range(count):
            members = vectors[labels == index]
            if len(members):
                updated[index] = _normalized_centroid(members)
        if np.allclose(updated, centers, atol=1e-5):
            centers = updated
            break
        centers = updated
    labels = (vectors @ centers.T).argmax(axis=1)
    return labels, centers


def build_visual_archetypes(pins, embeddings, max_archetypes=3):
    """Cluster reference images within each section and aggregate their metadata."""
    vectors = np.asarray(embeddings, dtype=np.float32)
    if len(pins or []) != len(vectors) or not len(vectors):
        return [], np.empty((0, 0), dtype=np.float32)
    grouped = defaultdict(list)
    for index, pin in enumerate(pins):
        if not isinstance(pin, dict):
            continue
        section = _normalize_section(pin)
        features = _features(pin)
        if features:
            grouped[section].append((index, pin, features))

    archetypes, centroids = [], []
    for section in sorted(grouped, key=str.casefold):
        records = grouped[section]
        size = len(records)
        cluster_count = min(
            max(1, int(max_archetypes or 3)),
            3 if size >= 9 else 2 if size >= 4 else 1,
        )
        section_vectors = vectors[[record[0] for record in records]]
        labels, section_centers = _cluster_vectors(section_vectors, cluster_count)
        for cluster_index in range(cluster_count):
            members = [records[i] for i, label in enumerate(labels) if int(label) == cluster_index]
            if not members:
                continue
            features = [item[2] for item in members]
            aggregate = _aggregate(features)
            colors = set(value for item in features for value in item["colors"])
            materials = set(value for item in features for value in item["materials"])
            silhouettes = set(value for item in features for value in item["silhouettes"])
            styles = set(value for item in features for value in item["styles"])
            details = set(value for item in features for value in item["details"])
            vibe = _infer_vibe(colors, materials, silhouettes, styles, details)
            descriptor = _describe(vibe, aggregate)
            vibe_words = set(vibe.split())
            label_parts = [vibe]
            for term in (
                aggregate["colors"][0] if aggregate["colors"] else "",
                aggregate["materials"][0] if aggregate["materials"] else "",
                aggregate["category"] if aggregate["category"] not in ("fashion item", "fashion items") else "",
            ):
                if term and term not in vibe_words and term not in label_parts:
                    label_parts.append(term)
            label = " ".join(label_parts[:4])
            pin_ids = sorted({
                str(pin.get("pin_id") or pin.get("src") or pin.get("title") or "")
                for _, pin, _ in members
            } - {""})
            centroid = section_centers[cluster_index]
            centroid_fingerprint = hashlib.sha1(
                np.round(centroid, 4).tobytes()
            ).hexdigest()[:12]
            identity = hashlib.sha1(
                (section + "|" + descriptor + "|" + "|".join(pin_ids) + "|" + centroid_fingerprint).encode("utf-8")
            ).hexdigest()[:12]
            archetypes.append({
                "id": identity,
                "section": section,
                "label": label,
                "vibe": vibe,
                "descriptor": descriptor,
                "reference_count": len(members),
                "colors": aggregate["colors"],
                "materials": aggregate["materials"],
                "silhouettes": aggregate["silhouettes"],
                "details": aggregate["details"],
                "styles": sorted(styles, key=str.casefold)[:6],
                "pin_ids": pin_ids,
                "centroid_fingerprint": centroid_fingerprint,
            })
            centroids.append(centroid)
    if not centroids:
        return [], np.empty((0, vectors.shape[1]), dtype=np.float32)
    return archetypes, np.vstack(centroids).astype(np.float32)

def build_section_archetypes(pins, max_archetypes=3):
    """Aggregate pins into up to three style archetypes for each Pinterest section."""
    grouped = defaultdict(lambda: defaultdict(list))
    for pin in pins or []:
        if not isinstance(pin, dict):
            continue
        section = _normalize_section(pin)
        features = _features(pin)
        if not features:
            continue
        key = features["vibe"]
        grouped[section][key].append((pin, features))

    output = []
    for section in sorted(grouped, key=str.casefold):
        clusters = sorted(
            grouped[section].items(),
            key=lambda pair: (-len(pair[1]), pair[0].casefold()),
        )[:max(1, int(max_archetypes or 3))]
        for index, (vibe, records) in enumerate(clusters, start=1):
            members = [features for _, features in records]
            aggregate = _aggregate(members)
            styles = set(value for item in members for value in item["styles"])
            descriptor = _describe(vibe, aggregate)
            vibe_words = set(vibe.split())
            label_parts = [vibe]
            for term in (
                aggregate["colors"][0] if aggregate["colors"] else "",
                aggregate["materials"][0] if aggregate["materials"] else "",
                aggregate["category"] if aggregate["category"] not in ("fashion item", "fashion items") else "",
            ):
                if term and term not in vibe_words and term not in label_parts:
                    label_parts.append(term)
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
                "colors": aggregate["colors"],
                "materials": aggregate["materials"],
                "silhouettes": aggregate["silhouettes"],
                "details": aggregate["details"],
                "styles": sorted(styles, key=str.casefold)[:6],
                "pin_ids": pin_ids,
            })
    return output
