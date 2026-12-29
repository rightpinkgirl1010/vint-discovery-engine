"""Pure-stdlib dupe matching and listing deduplication for Attic Radar.

Zero-cost stack: uses only Python's standard library (no paid APIs, no ML
runtime dependencies). Reads the same listing/pin fields as `matching.py`.
"""

from __future__ import annotations

import math
import re
import unicodedata
from typing import Any, Iterable

_TOKEN_RE = re.compile(r"[a-z0-9]+")

_STOPWORDS = frozenset(
    {
        "a", "an", "and", "are", "at", "by", "for", "from", "in", "is", "it",
        "new", "nwt", "nwot", "of", "on", "or", "pre", "owned", "preowned",
        "size", "sz", "the", "to", "used", "vintage", "vtg", "with",
        "women", "womens", "men", "mens",
    }
)

_COLOR_TERMS = (
    "black", "white", "cream", "ivory", "beige", "tan", "brown", "chocolate",
    "espresso", "burgundy", "wine", "red", "pink", "blush", "coral", "orange",
    "yellow", "gold", "silver", "grey", "gray", "charcoal", "navy", "blue",
    "denim", "green", "olive", "sage", "emerald", "purple", "lavender", "plum",
    "leopard", "metallic",
)

_MATERIAL_TERMS = (
    "leather", "suede", "velvet", "silk", "satin", "lace", "linen", "cotton",
    "wool", "cashmere", "denim", "canvas", "corduroy", "tweed", "nylon",
    "polyester", "rayon", "mesh", "beaded", "sequin", "patent", "faux",
)

_CATEGORY_SYNONYMS: dict[str, tuple[str, ...]] = {
    "handbag": ("handbag", "bag", "purse", "tote", "satchel", "crossbody", "clutch", "shoulder bag"),
    "shoe": ("shoe", "shoes", "boot", "boots", "heel", "heels", "pump", "pumps", "loafer", "flat", "sandal", "sneaker", "mule"),
    "clothing": ("clothing", "dress", "top", "blouse", "shirt", "sweater", "cardigan", "jacket", "coat", "blazer", "skirt", "pant", "pants", "jean", "jeans", "trouser"),
    "jewelry": ("jewelry", "necklace", "bracelet", "ring", "earring", "earrings", "brooch", "pendant", "chain"),
}

_TEXT_FIELDS = (
    "title", "description", "category", "subcategory", "name", "type",
    "color", "colour", "material", "fabric", "upper_material", "brand",
    "model", "model_name",
)


def normalize_text(value: Any) -> str:
    """Fold Unicode accents, lowercase, and collapse punctuation/whitespace."""
    if not isinstance(value, str):
        return ""
    decomposed = unicodedata.normalize("NFKD", value)
    ascii_text = decomposed.encode("ascii", "ignore").decode("ascii")
    cleaned = re.sub(r"[^a-zA-Z0-9\s]+", " ", ascii_text.lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def _record_text(record: dict[str, Any]) -> str:
    parts: list[str] = []
    for field in _TEXT_FIELDS:
        val = record.get(field)
        if isinstance(val, str) and val.strip():
            parts.append(val.strip())
    for aspect_field in ("item_aspects", "localizedAspects"):
        aspects = record.get(aspect_field)
        if isinstance(aspects, dict):
            for val in aspects.values():
                if isinstance(val, str) and val.strip():
                    parts.append(val.strip())
        elif isinstance(aspects, list):
            for entry in aspects:
                if isinstance(entry, dict):
                    val = entry.get("value")
                    if isinstance(val, str) and val.strip():
                        parts.append(val.strip())
    return normalize_text(" ".join(parts))


def tokenize(value: Any, *, drop_stopwords: bool = True) -> list[str]:
    """Return ordered unique tokens from text or a listing dict."""
    text = _record_text(value) if isinstance(value, dict) else normalize_text(value)
    tokens: list[str] = []
    seen: set[str] = set()
    for token in _TOKEN_RE.findall(text):
        if len(token) < 2:
            continue
        if drop_stopwords and token in _STOPWORDS:
            continue
        if token not in seen:
            seen.add(token)
            tokens.append(token)
    return tokens


def extract_attributes(record: dict[str, Any]) -> dict[str, Any]:
    """Extract normalized category, color, material, and brand attributes."""
    text = _record_text(record)
    padded = f" {text} "
    token_set = set(_TOKEN_RE.findall(text))

    colors = sorted({c for c in _COLOR_TERMS if c in token_set})
    materials = sorted({m for m in _MATERIAL_TERMS if m in token_set})

    category = normalize_text(record.get("category") or record.get("type") or "")
    inferred_category = ""
    if category in _CATEGORY_SYNONYMS:
        inferred_category = category
    else:
        for cat_name, synonyms in _CATEGORY_SYNONYMS.items():
            if any(f" {syn} " in padded for syn in synonyms):
                inferred_category = cat_name
                break

    brand_raw = record.get("brand")
    brand = normalize_text(brand_raw) if isinstance(brand_raw, str) else ""

    return {
        "category": inferred_category or category,
        "colors": colors,
        "materials": materials,
        "brand": brand,
    }


def _parse_price(record: dict[str, Any]) -> float | None:
    raw = record.get("price")
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        val = float(raw)
    elif isinstance(raw, str):
        cleaned = raw.strip().lstrip("$").replace(",", "")
        try:
            val = float(cleaned)
        except ValueError:
            return None
    else:
        return None
    if not math.isfinite(val) or val < 0:
        return None
    return round(val, 2)


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _overlap(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / min(len(a), len(b))


def score_dupe_pair(target: dict[str, Any], candidate: dict[str, Any]) -> dict[str, Any]:
    """Compute a transparent dupe similarity score in [0.0, 1.0]."""
    target_tokens = set(tokenize(target))
    cand_tokens = set(tokenize(candidate))
    matched_tokens = sorted(target_tokens & cand_tokens)

    jaccard = _jaccard(target_tokens, cand_tokens)
    overlap = _overlap(target_tokens, cand_tokens)
    text_score = 0.65 * jaccard + 0.35 * overlap

    target_attrs = extract_attributes(target)
    cand_attrs = extract_attributes(candidate)

    category_match = bool(
        target_attrs["category"]
        and cand_attrs["category"]
        and target_attrs["category"] == cand_attrs["category"]
    )
    shared_colors = sorted(set(target_attrs["colors"]) & set(cand_attrs["colors"]))
    shared_materials = sorted(set(target_attrs["materials"]) & set(cand_attrs["materials"]))
    same_brand = bool(
        target_attrs["brand"]
        and cand_attrs["brand"]
        and target_attrs["brand"] == cand_attrs["brand"]
    )

    color_bonus = 0.12 if shared_colors else 0.0
    material_bonus = 0.10 if shared_materials else 0.0
    category_bonus = 0.10 if category_match else 0.0
    category_penalty = (
        -0.20
        if target_attrs["category"]
        and cand_attrs["category"]
        and target_attrs["category"] != cand_attrs["category"]
        else 0.0
    )

    raw_score = 0.68 * text_score + color_bonus + material_bonus + category_bonus + category_penalty
    score = round(max(0.0, min(1.0, raw_score)), 4)

    target_price = _parse_price(target)
    cand_price = _parse_price(candidate)
    price_delta: float | None = None
    price_ratio: float | None = None
    if target_price is not None and cand_price is not None and target_price > 0:
        price_delta = round(cand_price - target_price, 2)
        price_ratio = round(cand_price / target_price, 3)

    return {
        "score": score,
        "score_breakdown": {
            "text_similarity": round(text_score, 4),
            "jaccard": round(jaccard, 4),
            "overlap": round(overlap, 4),
            "category_bonus": category_bonus,
            "color_bonus": color_bonus,
            "material_bonus": material_bonus,
            "category_penalty": category_penalty,
        },
        "matched_tokens": matched_tokens,
        "shared_attributes": {
            "category": target_attrs["category"] if category_match else "",
            "colors": shared_colors,
            "materials": shared_materials,
        },
        "same_brand": same_brand,
        "price_delta": price_delta,
        "price_ratio": price_ratio,
    }


def _clean_url(record: dict[str, Any]) -> str:
    url = record.get("url") or record.get("src") or ""
    if not isinstance(url, str):
        return ""
    return url.strip().rstrip("/").lower()


def find_dupes(
    target: dict[str, Any],
    candidates: Iterable[dict[str, Any]],
    *,
    limit: int = 5,
    min_score: float = 0.25,
    exclude_same_url: bool = True,
    exclude_same_id: bool = True,
    cheaper_only: bool = False,
) -> list[dict[str, Any]]:
    """Return top-ranked dupe candidates for `target` listing or reference pin."""
    if limit <= 0:
        return []

    target_url = _clean_url(target)
    target_id = str(target.get("id") or "").strip()
    target_price = _parse_price(target)

    ranked: list[dict[str, Any]] = []
    for cand in candidates:
        if not isinstance(cand, dict):
            continue
        if exclude_same_url and target_url and _clean_url(cand) == target_url:
            continue
        cand_id = str(cand.get("id") or "").strip()
        if exclude_same_id and target_id and cand_id == target_id:
            continue
        if cheaper_only and target_price is not None:
            cand_price = _parse_price(cand)
            if cand_price is None or cand_price >= target_price:
                continue

        scored = score_dupe_pair(target, cand)
        if scored["score"] < min_score:
            continue
        entry = dict(scored)
        entry["listing"] = cand
        ranked.append(entry)

    ranked.sort(
        key=lambda item: (
            -item["score"],
            item["price_delta"] if item["price_delta"] is not None else float("inf"),
            str(item["listing"].get("title") or ""),
        )
    )
    return ranked[:limit]


def _canonical_rank(record: dict[str, Any]) -> tuple[int, float, int]:
    has_image = 1 if any(
        isinstance(record.get(k), str) and record.get(k).strip()
        for k in ("image", "image_url", "img", "thumbnail")
    ) else 0
    price = _parse_price(record)
    populated = sum(1 for v in record.values() if v not in (None, "", [], {}))
    return (-has_image, price if price is not None else float("inf"), -populated)


def deduplicate_listings(
    listings: Iterable[dict[str, Any]],
    *,
    similarity_threshold: float = 0.88,
) -> list[dict[str, Any]]:
    """Collapse exact-URL and near-duplicate listings into canonical entries."""
    unique: list[dict[str, Any]] = []
    seen_urls: dict[str, int] = {}

    for item in listings:
        if not isinstance(item, dict):
            continue
        url = _clean_url(item)
        if url and url in seen_urls:
            idx = seen_urls[url]
            if _canonical_rank(item) < _canonical_rank(unique[idx]):
                unique[idx] = item
            continue

        matched_idx: int | None = None
        for idx, existing in enumerate(unique):
            if score_dupe_pair(existing, item)["score"] >= similarity_threshold:
                matched_idx = idx
                break

        if matched_idx is not None:
            if _canonical_rank(item) < _canonical_rank(unique[matched_idx]):
                old_url = _clean_url(unique[matched_idx])
                if old_url in seen_urls and seen_urls[old_url] == matched_idx:
                    del seen_urls[old_url]
                unique[matched_idx] = item
                if url:
                    seen_urls[url] = matched_idx
        else:
            new_idx = len(unique)
            unique.append(item)
            if url:
                seen_urls[url] = new_idx

    return unique
