"""Conservative text-evidence matching against Attic Radar's curated vintage model library."""
from __future__ import annotations
import argparse, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEFAULT_LIBRARY = ROOT / "data" / "model_recognition_library.json"
DEFAULT_LISTINGS = ROOT / "data" / "listings.json"
DEFAULT_OUTPUT = ROOT / "data" / "model_recognition.json"


def _alias_pattern(alias: str):
    words = [re.escape(part) for part in re.split(r"\\s+", str(alias).strip()) if part]
    if not words:
        return None
    return re.compile(r"(?<![a-z0-9])" + r"\\s+".join(words) + r"(?![a-z0-9])", re.I)


def recognize_listing(listing, models):
    title = str(listing.get("title") or "")
    description = str(listing.get("description") or "")
    found = []
    seen = set()
    for model in models:
        category = str(model.get("category") or "")
        if category not in {"bag", "shoe"}:
            continue
        for alias in sorted(model.get("aliases") or [], key=len, reverse=True):
            pattern = _alias_pattern(alias)
            if not pattern:
                continue
            title_hit = pattern.search(title)
            desc_hit = pattern.search(description) if not title_hit else None
            if not title_hit and not desc_hit:
                continue
            key = str(model.get("id") or alias)
            if key in seen:
                break
            seen.add(key)
            found.append({
                "model_id": key,
                "category": category,
                "brand": str(model.get("brand") or ""),
                "model": str(model.get("model") or ""),
                "era": str(model.get("era") or ""),
                "matched_alias": alias,
                "evidence_field": "title" if title_hit else "description",
                "confidence": 0.98 if title_hit else 0.88,
                "confidence_type": "lexical evidence strength, not probability",
                "features": list(model.get("features") or [])[:4],
            })
            break
    found.sort(key=lambda item: (item["evidence_field"] != "title", -len(item["matched_alias"])))
    return found[:5]


def build_snapshot(listings, library):
    models = library.get("models") if isinstance(library, dict) else []
    models = models if isinstance(models, list) else []
    rows = []
    for listing in listings if isinstance(listings, list) else []:
        if not isinstance(listing, dict):
            continue
        matches = recognize_listing(listing, models)
        if not matches:
            continue
        rows.append({
            "listing_id": str(listing.get("id") or listing.get("url") or ""),
            "title": str(listing.get("title") or "Vintage listing"),
            "url": str(listing.get("url") or ""),
            "image": str(listing.get("image") or ""),
            "price": listing.get("price"),
            "currency": str(listing.get("price_currency") or "USD"),
            "source": str(listing.get("source") or ""),
            "matches": matches,
        })
    return {
        "version": 1,
        "library_version": library.get("version", 1) if isinstance(library, dict) else 1,
        "listing_count": len(listings) if isinstance(listings, list) else 0,
        "recognized_listing_count": len(rows),
        "recognition_method": "explicit title/description alias matching only",
        "matches": rows,
    }


def run(listings_path=DEFAULT_LISTINGS, library_path=DEFAULT_LIBRARY, output_path=DEFAULT_OUTPUT):
    listings_data = json.loads(Path(listings_path).read_text(encoding="utf-8-sig"))
    library = json.loads(Path(library_path).read_text(encoding="utf-8-sig"))
    listings = listings_data.get("listings", []) if isinstance(listings_data, dict) else []
    snapshot = build_snapshot(listings, library)
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
    print(f"Model recognition: {snapshot['recognized_listing_count']} listing(s) with explicit model-name evidence from {snapshot['listing_count']} listings.", flush=True)
    return snapshot


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--listings", default=str(DEFAULT_LISTINGS))
    parser.add_argument("--library", default=str(DEFAULT_LIBRARY))
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    args = parser.parse_args()
    run(args.listings, args.library, args.output)


if __name__ == "__main__":
    main()
