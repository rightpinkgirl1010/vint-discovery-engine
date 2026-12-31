"""Explainable estate-sale intelligence for public sale listings.

Scores sale opportunities from public event text and listing-provided photo metadata.
It does not infer household wealth, resident traits, or contents not evidenced by a source.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
from pathlib import Path

CATEGORY_TERMS = {
    "handbags": (r"purse", r"handbag", r"pocketbook", r"leather bag", r"coach", r"dooney", r"designer bag", r"\\b(?:coach|dooney|prada|dior|fendi|celine|etro|furla|aigner|brighton|miu miu|bottega|gucci|chanel|louis vuitton|ysl)\\b"),
    "shoes": (r"shoes?", r"boots?", r"loafers?", r"mary janes?", r"heels?", r"sneakers?", r"new rock", r"miu miu", r"tory burch", r"aigner"),
    "clothing": (r"clothing", r"wardrobe", r"closet", r"vintage apparel", r"garments", r"jackets?", r"coats?", r"y2k", r"1970s", r"1980s", r"1990s", r"2000s"),
    "jewelry": (r"jewell?ery", r"costume jewelry", r"gold", r"silver", r"watches?"),
    "accessories": (r"scarves?", r"belts?", r"accessories", r"eyeglasses", r"sunglasses"),
    "collectibles": (r"collection", r"vinyl", r"records?", r"ephemera", r"memorabilia", r"antiques?"),
}
UNDERDESCRIBED = (
    (r"misc(?:ellaneous)?", "Vague/mixed-item wording"),
    (r"contents? of", "Contents described broadly"),
    (r"boxes? of", "Boxed or unitemized contents"),
    (r"closet clean.?out", "Closet cleanout wording"),
    (r"household items?", "Broad household description"),
    (r"old (?:bags?|purses?|clothes?)", "Potentially under-described vintage category"),
    (r"assorted", "Assorted items; item-level details may be missing"),
    (r"everything must go", "Clearance/cleanout wording"),
    (r"moving sale", "Moving-sale context"),
    (r"downsizing", "Downsizing sale wording"),
    (r"estate contents?", "Broad estate-contents wording"),
    (r"mom'?s|mother'?s|grandma'?s|grandmother'?s", "Family/attic language in public listing"),
    (r"attic|basement|storage unit", "Storage/attic cleanout wording"),
    (r"trunk|old collection|keepsakes|inherited", "Stored or inherited items may be under-described"),
)
LOT_TERMS = (r"lot of", r"bulk", r"box lot", r"entire collection", r"whole collection", r"mixed lot", r"take all")
PRICE_TERMS = (r"negotiable", r"make an offer", r"best offer", r"priced to sell", r"reduced", r"half.?price", r"discount")
NEGATIVE_TERMS = (r"furniture only", r"tools only", r"vehicle auction", r"tractor", r"real estate only")
DATE_KEYS = ("event_date", "start_date", "sale_date", "date")
PHOTO_KEYS = ("photos", "images", "image_urls", "photo_urls", "gallery")
URL_KEYS = ("url", "source_url", "listing_url")


def _text(row):
    values = [row.get(k) for k in ("title", "description", "details", "notes", "category", "sale_type", "tags")]
    if isinstance(row.get("tags"), list):
        values[-1] = " ".join(map(str, row["tags"]))
    return " ".join(str(v) for v in values if v is not None).strip()


def _matches(patterns, text):
    return [label for pattern, label in patterns if re.search(pattern, text, re.I)]


def _photo_count(row):
    for key in PHOTO_KEYS:
        value = row.get(key)
        if isinstance(value, list):
            return len([x for x in value if x])
        if isinstance(value, str) and value.strip():
            return 1
    count = row.get("photo_count") or row.get("image_count") or 0
    try:
        return max(0, int(count))
    except (TypeError, ValueError):
        return 0


def _event_date(row):
    for key in DATE_KEYS:
        value = row.get(key)
        if value:
            return str(value)[:10]
    return ""


def score_sale(row):
    """Return a stable, explainable 0-100 score and evidence breakdown."""
    text = _text(row)
    categories = []
    category_hits = {}
    for category, patterns in CATEGORY_TERMS.items():
        hits = [p for p in patterns if re.search(p, text, re.I)]
        if hits:
            categories.append(category)
            category_hits[category] = hits[:4]

    evidence = []
    score = 0
    category_points = min(42, len(categories) * 11)
    if category_points:
        score += category_points
        evidence.append({"type": "inventory", "label": "Relevant item categories", "detail": ", ".join(categories), "points": category_points})

    under = _matches(UNDERDESCRIBED, text)
    under_points = min(20, len(under) * 5)
    if under_points:
        score += under_points
        evidence.append({"type": "discovery", "label": "Overlooked-item language", "detail": "; ".join(under[:4]), "points": under_points})

    lot_hits = [p for p in LOT_TERMS if re.search(p, text, re.I)]
    lot_points = 9 if lot_hits else 0
    if lot_points:
        score += lot_points
        evidence.append({"type": "opportunity", "label": "Bulk/lot signal", "detail": ", ".join(lot_hits[:3]), "points": lot_points})

    price_hits = [p for p in PRICE_TERMS if re.search(p, text, re.I)]
    price_points = 5 if price_hits else 0
    if price_points:
        score += price_points
        evidence.append({"type": "opportunity", "label": "Potential price flexibility", "detail": ", ".join(price_hits[:3]), "points": price_points})

    photos = _photo_count(row)
    photo_points = min(12, photos * 2)
    if photos:
        score += photo_points
        evidence.append({"type": "visual", "label": "Photo coverage", "detail": f"{photos} source-provided photo(s); visual contents are not automatically verified", "points": photo_points})

    date = _event_date(row)
    date_points = 6 if date else 0
    if date_points:
        score += date_points
        evidence.append({"type": "timing", "label": "Dated sale event", "detail": date, "points": date_points})

    location = bool(row.get("address") or row.get("neighborhood") or row.get("city") or row.get("zip") or row.get("postal_code"))
    if location:
        score += 4
        evidence.append({"type": "logistics", "label": "Public location context", "detail": "Location details supplied by source; verify before travel", "points": 4})

    negative = [p for p in NEGATIVE_TERMS if re.search(p, text, re.I)]
    penalty = min(25, len(negative) * 12)
    if penalty:
        score -= penalty
        evidence.append({"type": "caution", "label": "Likely low relevance", "detail": ", ".join(negative), "points": -penalty})

    score = max(0, min(100, score))
    if score >= 65:
        tier = "priority"
    elif score >= 40:
        tier = "promising"
    elif score >= 20:
        tier = "watch"
    else:
        tier = "low-signal"

    photos_present = photos > 0
    confidence = "medium" if categories and (photos_present or len(text) >= 180) else "low"
    if categories and photos_present and len(text) >= 180:
        confidence = "higher"
    return {
        "score": score, "tier": tier, "confidence": confidence,
        "categories": categories, "category_evidence": category_hits,
        "photo_count": photos, "evidence": evidence,
        "caveat": "Discovery ranking only. Photos and text are source evidence, not item authentication, appraisal, or confirmation of availability.",
    }


def build_intelligence(rows, updated=None):
    """Deduplicate public sale rows and rank the whole sale by evidence."""
    unique = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        key = str(row.get("id") or row.get("url") or row.get("source_url") or row.get("title") or "")
        if not key:
            continue
        prior = unique.get(key, {})
        unique[key] = {**prior, **row}
    results = []
    for row in unique.values():
        scored = score_sale(row)
        if not scored["score"]:
            continue
        results.append({
            "id": row.get("id") or row.get("url") or row.get("title"),
            "title": row.get("title") or "Public sale listing",
            "description": row.get("description") or row.get("details") or "",
            "source": row.get("source") or row.get("platform") or "Public source",
            "url": row.get("source_url") or row.get("url") or row.get("listing_url") or "",
            "event_date": _event_date(row),
            "city": row.get("city") or "",
            "state": row.get("state") or "",
            "address": row.get("address"),
            "address_withheld": bool(row.get("address_withheld")),
            "photos": row.get("photos") or row.get("images") or row.get("image_urls") or row.get("photo_urls") or [],
            **scored,
        })
    results.sort(key=lambda x: (x["score"], x["photo_count"], x["event_date"]), reverse=True)
    return {"updated": updated or dt.datetime.now(dt.timezone.utc).isoformat(), "count": len(results), "method": "public-sale-text-and-photo-metadata-v1", "events": results}


def load_rows(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return []
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        rows = data.get("events") or data.get("sales") or data.get("listings") or []
        return rows if isinstance(rows, list) else []
    return []


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", action="append", default=[])
    parser.add_argument("--output", default="data/estate_intelligence.json")
    args = parser.parse_args()
    rows = []
    for source in args.input:
        rows.extend(load_rows(source))
    payload = build_intelligence(rows)
    target = Path(args.output)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(target.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(target)
    print(f"Estate intelligence: ranked {payload['count']} public sale(s) -> {target}")


if __name__ == "__main__":
    main()
