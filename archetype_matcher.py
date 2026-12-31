"""Fast Pinterest archetype lane.

This pass clusters actual Pinterest reference photos into section-level
visual archetypes, then embeds listing photos against those CLIP centroids.
It is intentionally preliminary and never writes qualified pinMatches or
contributes to the 50% Pinterest target.
"""
import concurrent.futures
import datetime
import hashlib
import html
import io
import json
import pathlib
import re
import sys
import xml.etree.ElementTree as ET

import requests
from PIL import Image, ImageOps
from sentence_transformers import SentenceTransformer

from pinterest.api import access_token, load_board_pins
from pinterest.archetypes import (VISUAL_TAG_PROMPTS, apply_visual_tag_scores, build_section_archetypes, build_visual_archetypes)
from shop_all import balanced_match_batch, pin_image_key
from estate_visual_discovery import rank_estate_photo_matches
from listing_filters import is_excluded_reference

ROOT = pathlib.Path(__file__).resolve().parent
SNAPSHOT = ROOT / "data" / "listings.json"
MAX_REFERENCES = 1800
MAX_API_REFERENCES = 500
MAX_PHOTOS_PER_RUN = 1500
MAX_ESTATE_PHOTOS_PER_RUN = 240
FEEDS = ["https://www.pinterest.com/rightpinkgirl10/outfits.rss"]
USER_AGENT = "AtticRadar/1.0 (personal vintage discovery; public images only)"


def _load_reference_metadata():
    pins = []
    manifest_path = ROOT / "data" / "pinterest_manifest.json"
    if manifest_path.exists():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
            for item in manifest.get("items") or []:
                if not isinstance(item, dict):
                    continue
                file = str(item.get("file") or "").strip()
                image_url = str(item.get("image_url") or "").strip()
                source = "Pins/" + file if file else image_url
                if not source:
                    continue
                category = str(item.get("category") or "Pinterest").strip()
                title = str(item.get("title") or item.get("filename") or "").strip()
                if title and re.fullmatch(r"pinterest_(?:e1_)?[A-Za-z0-9_-]{8,}", pathlib.PurePosixPath(title).stem, re.I):
                    title = ""
                if not title and file:
                    stem = pathlib.PurePosixPath(file).stem
                    if not re.fullmatch(r"pinterest_(?:e1_)?[A-Za-z0-9_-]{8,}", stem, re.I):
                        title = re.sub(r"[_-]+", " ", stem).strip()
                description = html.unescape(re.sub(r"<[^>]+>", " ", str(item.get("description") or ""))).strip()
                pin_id = str(item.get("pin_id") or item.get("id") or "").strip()
                pins.append({
                    "id": pin_id or source,
                    "pin_id": pin_id,
                    "src": source,
                    "board": category,
                    "section": category,
                    "category": category,
                    "title": title,
                    "description": description,
                    "url": item.get("url"),
                    "source": item.get("source") or ("pinterest-local" if file else "pinterest-rss"),
                    "_visual_only": not bool(title or description),
                })
        except (OSError, ValueError, TypeError) as exc:
            print("Pinterest manifest unavailable; falling back to local folder scan:", str(exc)[:140], flush=True)

    if not pins:
        try:
            from pinterest_pin_sync import scan_local_images
            for item in scan_local_images(ROOT / "Pins"):
                file = str(item.get("file") or "")
                pins.append({
                    "id": item.get("id"),
                    "pin_id": item.get("pin_id"),
                    "src": "Pins/" + file,
                    "board": item.get("category") or "Pinterest",
                    "section": item.get("category") or "Pinterest",
                    "category": item.get("category") or "Pinterest",
                    "title": "",
                    "description": "",
                    "source": "pinterest-local",
                    "_visual_only": True,
                })
        except Exception as exc:
            print("Local Pinterest image scan unavailable:", str(exc)[:140], flush=True)

    try:
        api_pins = load_board_pins(
            max_boards=100,
            max_pins_per_board=MAX_API_REFERENCES,
            max_total_pins=MAX_API_REFERENCES,
        )
        by_id = {str(pin.get("pin_id") or pin.get("id")): index for index, pin in enumerate(pins)
                 if pin.get("pin_id") or pin.get("id")}
        for api_pin in api_pins:
            pin = dict(api_pin)
            pid = str(pin.get("pin_id") or pin.get("id") or "").strip()
            if pid and pid in by_id:
                prior = pins[by_id[pid]]
                for field in ("title", "description", "url"):
                    if not prior.get(field) and pin.get(field):
                        prior[field] = pin[field]
                if prior.get("_visual_only") and (pin.get("title") or pin.get("description")):
                    prior["_visual_only"] = False
                continue
            pin["_visual_only"] = not bool(pin.get("title") or pin.get("description"))
            pins.append(pin)
            if pid:
                by_id[pid] = len(pins) - 1
    except Exception as exc:
        print("Pinterest API metadata unavailable:", str(exc)[:180], flush=True)
        if access_token():
            print(
                "Continuing the Pinterest style pass with local/RSS references; "
                "replace the repository's Pinterest OAuth access-token secret to restore account imports.",
                flush=True,
            )

    unique, seen = [], set()
    for pin in pins:
        key = str(pin.get("pin_id") or pin.get("id") or pin.get("src") or "")
        if not key or key in seen or is_excluded_reference(pin):
            continue
        seen.add(key)
        unique.append(pin)
    return unique[:MAX_REFERENCES]


def _open_image(source):
    source = str(source or "")
    if source.startswith(("http://", "https://")):
        response = requests.get(
            source, timeout=(5, 12),
            headers={"User-Agent": USER_AGENT, "Accept": "image/avif,image/webp,image/*,*/*;q=0.8"},
        )
        response.raise_for_status()
        payload = response.content
    else:
        path = (ROOT / source).resolve()
        if ROOT not in path.parents and path != ROOT:
            raise ValueError("Local image path escaped the project")
        payload = path.read_bytes()
    with Image.open(io.BytesIO(payload)) as image:
        image = image.convert("RGB")
        image = ImageOps.contain(image, (512, 512))
        return image.copy()


def _archetype_key(archetypes):
    payload = json.dumps(archetypes, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(("pinterest-archetypes-v6|" + payload).encode("utf-8")).hexdigest()[:16]


def _estate_photo_urls(event):
    raw = event.get("photos") or event.get("images") or event.get("image_urls") or event.get("photo_urls") or []
    if isinstance(raw, str):
        raw = [raw]
    urls = []
    for item in raw if isinstance(raw, list) else []:
        if isinstance(item, dict):
            item = next((item.get(key) for key in ("url", "image_url", "src", "original", "large", "thumbnail") if item.get(key)), "")
        value = str(item or "").strip()
        if value.startswith(("https://", "http://")) and value not in urls:
            urls.append(value)
    return urls


def _run_estate_visual_discovery(model, valid_pins, reference_vectors, reference_key):
    """Compare public sale-gallery photos with Pinterest reference images."""
    snapshot_path = ROOT / "data" / "estate_intelligence.json"
    output_path = ROOT / "data" / "estate_visual_discovery.json"
    try:
        estate = json.loads(snapshot_path.read_text(encoding="utf-8-sig"))
        events = estate.get("events") or []
    except (OSError, ValueError, TypeError):
        events = []
    photo_rows = []
    seen = set()
    for event in events if isinstance(events, list) else []:
        if not isinstance(event, dict):
            continue
        sale_id = str(event.get("id") or event.get("url") or event.get("title") or "")
        for photo_url in _estate_photo_urls(event):
            key = (sale_id, photo_url)
            if key in seen:
                continue
            seen.add(key)
            photo_rows.append({
                "sale_id": sale_id,
                "sale_title": str(event.get("title") or "Public sale"),
                "sale_url": str(event.get("url") or ""),
                "photo_url": photo_url,
            })
    photo_rows = photo_rows[:MAX_ESTATE_PHOTOS_PER_RUN]
    previous = {}
    try:
        old = json.loads(output_path.read_text(encoding="utf-8-sig"))
        if old.get("reference_key") == reference_key:
            previous = {
                (str(item.get("sale_id") or ""), str(item.get("photo_url") or "")): item
                for item in old.get("matches", []) if isinstance(item, dict)
            }
    except (OSError, ValueError, TypeError):
        pass
    todo = [row for row in photo_rows if (row["sale_id"], row["photo_url"]) not in previous]
    new_matches = []
    if todo and len(reference_vectors):
        completed = 0
        for start in range(0, len(todo), 32):
            batch = todo[start:start + 32]
            images, valid_rows = [], []
            with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
                futures = {pool.submit(_open_image, row["photo_url"]): row for row in batch}
                for future in concurrent.futures.as_completed(futures):
                    row = futures[future]
                    try:
                        images.append(future.result())
                        valid_rows.append(row)
                    except Exception as exc:
                        print("Estate sale photo skipped:", row["photo_url"][:100], str(exc)[:120], flush=True)
            if not images:
                continue
            vectors = model.encode(images, normalize_embeddings=True, batch_size=24, show_progress_bar=False)
            rows_with_vectors = [
                {**row, "vector": vector}
                for row, vector in zip(valid_rows, vectors)
            ]
            new_matches.extend(rank_estate_photo_matches(rows_with_vectors, reference_vectors, valid_pins, limit=3))
            completed += len(valid_rows)
            print(f"Estate Visual Discovery: {min(start + len(batch), len(todo))}/{len(todo)} sale photos attempted; {completed} analyzed.", flush=True)
    matches = list(previous.values()) + new_matches
    current_keys = {(row["sale_id"], row["photo_url"]) for row in photo_rows}
    matches = [item for item in matches if (str(item.get("sale_id") or ""), str(item.get("photo_url") or "")) in current_keys]
    matches.sort(key=lambda item: (str(item.get("sale_title") or "").casefold(), str(item.get("photo_url") or "")))
    payload = {
        "updated": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "method": "clip-image-to-image-v1",
        "reference_key": reference_key,
        "reference_count": len(valid_pins),
        "photo_count": len(photo_rows),
        "matched_photo_count": len(matches),
        "matches": matches,
        "caveat": "Similarity ranks visual resemblance between source sale photos and Pinterest reference images. It is not a probability, exact-item match, brand identification, authentication, appraisal, or confirmation of availability.",
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = output_path.with_suffix(".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(output_path)
    print(f"Estate Visual Discovery saved: {len(matches)} sale-photo comparisons -> {output_path}", flush=True)


def run():
    if not SNAPSHOT.exists():
        print("No saved listing snapshot; archetype lane skipped.", flush=True)
        return 0
    data = json.loads(SNAPSHOT.read_text(encoding="utf-8-sig"))
    listings = data.get("listings") or []
    photo_rows = [row for row in listings if row.get("image")]
    if not photo_rows:
        print("No listing photos available for archetype matching.", flush=True)
        return 0

    pins = _load_reference_metadata()
    if not pins:
        print("No Pinterest reference metadata available; archetype lane skipped.", flush=True)
        return 0

    model = SentenceTransformer("clip-ViT-B-32")
    reference_images, valid_pins = [], []
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
        futures = {pool.submit(_open_image, pin.get("src")): pin for pin in pins}
        for future in concurrent.futures.as_completed(futures):
            pin = futures[future]
            try:
                reference_images.append(future.result())
                valid_pins.append(pin)
            except Exception as exc:
                print("Pinterest reference image skipped:", pin.get("src", ""), str(exc)[:120], flush=True)

    if reference_images:
        reference_vectors = model.encode(
            reference_images, normalize_embeddings=True, batch_size=24, show_progress_bar=False,
        )
        text_vectors = model.encode(
            [entry[2] for entry in VISUAL_TAG_PROMPTS],
            normalize_embeddings=True, batch_size=64, show_progress_bar=False,
        )
        similarities = reference_vectors @ text_vectors.T
        valid_pins = apply_visual_tag_scores(valid_pins, similarities)
        archetypes, archetype_vectors = build_visual_archetypes(
            valid_pins, reference_vectors, max_archetypes=5,
        )
        reference_count = len(valid_pins)
        clustering_method = "clip-image-centroid"
    else:
        # Metadata-only fallback keeps the lane useful if reference image hosts
        # are temporarily unavailable. It remains preliminary and never qualifies.
        archetypes = build_section_archetypes(pins, max_archetypes=3)
        archetype_vectors = model.encode(
            [item["descriptor"] for item in archetypes],
            normalize_embeddings=True, batch_size=64, show_progress_bar=False,
        ) if archetypes else []
        reference_count = len(pins)
        clustering_method = "metadata-text-fallback"

    if reference_images:
        try:
            _run_estate_visual_discovery(model, valid_pins, reference_vectors, reference_key if "reference_key" in locals() else _archetype_key(archetypes))
        except Exception as exc:
            print("::warning::Estate Visual Discovery skipped; sale scanner remains available: " + str(exc)[:180], flush=True)

    if not archetypes:
        print("No usable Pinterest section archetypes; full matching queue remains unchanged.", flush=True)
        shop_all = data.setdefault("shop_all", {})
        shop_all["pinterest_archetypes"] = []
        shop_all["archetype_matching"] = {
            "status": "waiting_for_references",
            "version": 6,
            "reference_count": reference_count,
            "photo_listings": len(photo_rows),
            "processed": 0,
            "pending": len(photo_rows),
            "checked": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        }
        temporary = SNAPSHOT.with_suffix(".archetypes.tmp")
        temporary.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        temporary.replace(SNAPSHOT)
        return 0

    reference_key = _archetype_key(archetypes)
    old_by_id = {str(row.get("id")): row for row in listings if row.get("id")}
    todo = []
    for row in photo_rows:
        old = old_by_id.get(str(row.get("id")))
        current_image_key = pin_image_key(row.get("image"))
        if (old and old.get("pinArchetypeVersion") == 6
                and old.get("pinArchetypeKey") == reference_key
                and old.get("pinArchetypeImageKey") == current_image_key
                and isinstance(old.get("pinArchetypeMatches"), list)):
            row["pinArchetypeKey"] = reference_key
            continue
        todo.append(row)

    selected = balanced_match_batch(todo, MAX_PHOTOS_PER_RUN)
    print(
        "Pinterest reference sections: " + ", ".join(sorted({item["section"] for item in archetypes})),
        flush=True,
    )
    print(
        f"Pinterest archetype lane: {len(archetypes)} descriptors across "
        f"{len({a['section'] for a in archetypes})} sections; "
        f"{len(selected)}/{len(todo)} listing photos selected.",
        flush=True,
    )
    if selected:
        completed = 0
        for start in range(0, len(selected), 48):
            rows = selected[start:start + 48]
            images, valid_rows = [], []
            with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
                futures = {pool.submit(_open_image, row.get("image")): row for row in rows}
                for future in concurrent.futures.as_completed(futures):
                    row = futures[future]
                    try:
                        images.append(future.result())
                        valid_rows.append(row)
                    except Exception as exc:
                        print("Archetype listing photo skipped:", row.get("id", ""), str(exc)[:120], flush=True)
            if not images:
                continue
            image_vectors = model.encode(
                images, normalize_embeddings=True, batch_size=24, show_progress_bar=False,
            )
            scores = image_vectors @ archetype_vectors.T
            for row, row_scores in zip(valid_rows, scores):
                order = sorted(range(len(archetypes)), key=lambda i: float(row_scores[i]), reverse=True)[:3]
                row["pinArchetypeMatches"] = [
                    {
                        "archetype_id": archetypes[index]["id"],
                        "section": archetypes[index]["section"],
                        "label": archetypes[index]["label"],
                        "descriptor": archetypes[index]["descriptor"],
                        "affinity": round(float(row_scores[index]), 4),
                        "reference_count": archetypes[index]["reference_count"],
                        "stage": "preliminary",
                    }
                    for index in order
                ]
                row["pinArchetypeKey"] = reference_key
                row["pinArchetypeVersion"] = 6
                row["pinArchetypeImageKey"] = pin_image_key(row.get("image"))
                completed += 1
            print(
                f"Archetype pass progress: {min(start + len(rows), len(selected))}/{len(selected)} attempted; "
                f"{completed} completed.",
                flush=True,
            )

    processed = sum(
        1 for row in photo_rows
        if row.get("pinArchetypeVersion") == 6
        and row.get("pinArchetypeKey") == reference_key
        and row.get("pinArchetypeImageKey") == pin_image_key(row.get("image"))
        and isinstance(row.get("pinArchetypeMatches"), list)
    )
    pending = max(0, len(photo_rows) - processed)
    checked = datetime.datetime.now(datetime.timezone.utc).isoformat()
    shop_all = data.setdefault("shop_all", {})
    shop_all["pinterest_archetypes"] = [
        {key: item.get(key) for key in (
            "id", "section", "label", "vibe", "descriptor", "reference_count",
            "colors", "materials", "silhouettes", "details", "bag_shapes", "styles",
        )}
        for item in archetypes
    ]
    shop_all["archetype_matching"] = {
        "status": "complete" if pending == 0 else "pending",
        "version": 6,
        "reference_key": reference_key,
        "reference_count": reference_count,
        "local_reference_count": sum(1 for pin in valid_pins if pin.get("source") == "pinterest-local"),
        "rss_reference_count": sum(1 for pin in valid_pins if pin.get("source") == "pinterest-rss"),
        "visual_tagged_reference_count": sum(1 for pin in valid_pins if pin.get("visual_tags")),
        "clustering_method": clustering_method,
        "archetype_count": len(archetypes),
        "photo_listings": len(photo_rows),
        "processed": processed,
        "pending": pending,
        "processed_this_run": completed if selected else 0,
        "batch_limit": MAX_PHOTOS_PER_RUN,
        "checked": checked,
    }
    sources = data.setdefault("sources", [])
    sources[:] = [source for source in sources if source.get("name") != "Pinterest archetype pre-match"]
    sources.append({
        "name": "Pinterest archetype pre-match",
        "status": "ok" if pending == 0 else "partial",
        "count": processed,
        "message": (
            f"{processed}/{len(photo_rows)} listing photos have preliminary visual-cluster hints; "
            f"{pending} still queued across {len(archetypes)} descriptors. These are not qualified matches."
        ),
        "checked": checked,
    })
    temporary = SNAPSHOT.with_suffix(".archetypes.tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    temporary.replace(SNAPSHOT)
    print(
        f"Pinterest archetype pass saved: {processed}/{len(photo_rows)} photos; "
        f"{pending} pending. Full image-to-image matching remains separate.",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(run())
    except Exception as exc:
        print("::warning::Pinterest archetype pass failed; ordinary listings remain publishable:", str(exc)[:220], flush=True)
        raise SystemExit(0)
