"""Fast Pinterest archetype lane.

This pass clusters actual Pinterest reference photos into section-level
visual archetypes, then embeds listing photos against those CLIP centroids.
It is intentionally preliminary and never writes qualified pinMatches or
contributes to the 50% Pinterest target.
"""
import concurrent.futures
import datetime
import hashlib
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
from pinterest.archetypes import build_section_archetypes, build_visual_archetypes
from shop_all import balanced_match_batch, pin_image_key
from listing_filters import is_excluded_reference

ROOT = pathlib.Path(__file__).resolve().parent
SNAPSHOT = ROOT / "data" / "listings.json"
MAX_REFERENCES = 500
MAX_PHOTOS_PER_RUN = 480
FEEDS = ["https://www.pinterest.com/rightpinkgirl10/outfits.rss"]
USER_AGENT = "AtticRadar/1.0 (personal vintage discovery; public images only)"


def _load_reference_metadata():
    pins = []
    for folder in sorted((p for p in ROOT.iterdir() if p.is_dir() and p.name.lower() == "pins")):
        for path in sorted(folder.rglob("*")):
            if path.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
                continue
            pins.append({
                "src": path.relative_to(ROOT).as_posix(),
                "board": "Outfits",
                "section": path.parent.name if path.parent != folder else "",
                "title": re.sub(r"[_-]+", " ", path.stem),
                "description": "",
            })

    try:
        pins.extend(load_board_pins(
            max_boards=100,
            max_pins_per_board=MAX_REFERENCES,
            max_total_pins=MAX_REFERENCES,
        ))
    except Exception as exc:
        print("Pinterest API metadata unavailable:", str(exc)[:180], flush=True)
        if access_token():
            print(
                "Continuing the preliminary Pinterest pass with local/RSS references; "
                "replace the repository's Pinterest OAuth access-token secret to restore account imports.",
                flush=True,
            )

    for feed in FEEDS:
        if feed.rstrip("/").lower().endswith("/feed.rss"): continue
        try:
            response = requests.get(feed, timeout=15, headers={"User-Agent": USER_AGENT})
            response.raise_for_status()
            root = ET.fromstring(response.content)
            for item in root.iter("item"):
                description = item.findtext("description") or ""
                image = re.search(r"""src=["']([^"']+)["']""", description)
                if not image:
                    continue
                pins.append({
                    "src": image.group(1),
                    "url": item.findtext("link") or "",
                    "board": "Pinterest feed",
                    "section": "",
                    "title": item.findtext("title") or "",
                    "description": re.sub(r"<[^>]+>", " ", description),
                })
        except Exception as exc:
            print("Pinterest RSS metadata unavailable:", str(exc)[:140], flush=True)

    unique, seen = [], set()
    for pin in pins:
        key = str(pin.get("pin_id") or pin.get("src") or "")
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
    return hashlib.sha256(("pinterest-archetypes-v4|" + payload).encode("utf-8")).hexdigest()[:16]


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
        archetypes, archetype_vectors = build_visual_archetypes(
            valid_pins, reference_vectors, max_archetypes=3,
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

    if not archetypes:
        print("No usable Pinterest section archetypes; full matching queue remains unchanged.", flush=True)
        shop_all = data.setdefault("shop_all", {})
        shop_all["archetype_matching"] = {
            "status": "waiting_for_references",
            "version": 4,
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
        if (old and old.get("pinArchetypeVersion") == 4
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
                row["pinArchetypeVersion"] = 4
                row["pinArchetypeImageKey"] = pin_image_key(row.get("image"))
                completed += 1
            print(
                f"Archetype pass progress: {min(start + len(rows), len(selected))}/{len(selected)} attempted; "
                f"{completed} completed.",
                flush=True,
            )

    processed = sum(
        1 for row in photo_rows
        if row.get("pinArchetypeVersion") == 4
        and row.get("pinArchetypeKey") == reference_key
        and row.get("pinArchetypeImageKey") == pin_image_key(row.get("image"))
        and isinstance(row.get("pinArchetypeMatches"), list)
    )
    pending = max(0, len(photo_rows) - processed)
    checked = datetime.datetime.now(datetime.timezone.utc).isoformat()
    shop_all = data.setdefault("shop_all", {})
    shop_all["archetype_matching"] = {
        "status": "complete" if pending == 0 else "pending",
        "version": 4,
        "reference_key": reference_key,
        "reference_count": reference_count,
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
