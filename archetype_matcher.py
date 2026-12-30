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
import numpy as np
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
MAX_REFERENCES = 1800
MAX_API_REFERENCES = 500
MAX_PHOTOS_PER_RUN = 480
FEEDS = ["https://www.pinterest.com/rightpinkgirl10/outfits.rss"]
USER_AGENT = "AtticRadar/1.0 (personal vintage discovery; public images only)"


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


def infer_visual_tags(model, image_vectors, pins):
    prompts = [entry[2] for entry in VISUAL_TAG_PROMPTS]
    text_vectors = model.encode(
        prompts, normalize_embeddings=True, batch_size=64, show_progress_bar=False,
    )
    similarities = np.asarray(image_vectors, dtype=np.float32) @ np.asarray(text_vectors, dtype=np.float32).T
    return apply_visual_tag_scores(pins, similarities)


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
                if title and re.fullmatch(r"pinterest_(?:e1_)?\d+", pathlib.PurePosixPath(title).stem, re.I):
                    title = ""
                if not title and file:
                    stem = pathlib.PurePosixPath(file).stem
                    if not re.fullmatch(r"pinterest_(?:e1_)?\d+", stem, re.I):
                        title = re.sub(r"[_-]+", " ", stem).strip()
                description = html.unescape(re.sub(r"<[^>]+>", " ", str(item.get("description") or ""))).strip()
                pin_id = str(item.get("pin_id") or item.get("id") or "").strip()
                pins.append({
                    "id": pin_id or source,
                    "pin_id": pin_id,
                    "src": source,
                    "board": category,
                    "section": category,
                    "title": title,
                    "description": description,
                    "url": item.get("url"),
                    "source": item.get("source") or ("pinterest-local" if file else "pinterest-rss"),
                    "_visual_only": not bool(title or description),
                })
        except (OSError, ValueError, TypeError) as exc:
            print("Pinterest manifest unavailable; falling back to local folder scan:", str(exc)[:140], flush=True)

    if not pins:
        for folder in sorted((p for p in ROOT.iterdir() if p.is_dir() and p.name.lower() == "pins")):
            for path in sorted(folder.rglob("*")):
                if path.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
                    continue
                stem = path.stem
                title = "" if re.fullmatch(r"pinterest_(?:e1_)?\\d+", stem, re.I) else re.sub(r"[_-]+", " ", stem)
                pins.append({
                    "src": path.relative_to(ROOT).as_posix(),
                    "board": path.parent.name,
                    "section": path.parent.name if path.parent != folder else "",
                    "title": title,
                    "description": "",
                    "_visual_only": not bool(title),
                })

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
                "Continuing the preliminary Pinterest pass with local/RSS references; "
                "replace the repository's Pinterest OAuth access-token secret to restore account imports.",
                flush=True,
            )

    if not any(pin.get("source") == "pinterest-rss" for pin in pins):
        for feed in FEEDS:
            if feed.rstrip("/").lower().endswith("/feed.rss"):
                continue
            try:
                response = requests.get(feed, timeout=15, headers={"User-Agent": USER_AGENT})
                response.raise_for_status()
                root = ET.fromstring(response.content)
                for item in root.iter("item"):
                    description = item.findtext("description") or ""
                    image = re.search(r"""src=["']([^"']+)["']""", description)
                    if not image:
                        continue
                    link = item.findtext("link") or ""
                    id_match = re.search(r"/pin/((?:e1_)?[A-Za-z0-9_-]{12,})(?:/|$|[?#])", link)
                    pins.append({
                        "pin_id": id_match.group(1) if id_match else "",
                        "src": image.group(1),
                        "url": link,
                        "board": "Outfits",
                        "section": "Outfits",
                        "title": item.findtext("title") or "",
                        "description": re.sub(r"<[^>]+>", " ", description),
                        "source": "pinterest-rss",
                        "_visual_only": not bool(item.findtext("title") or description),
                    })
            except Exception as exc:
                print("Pinterest RSS metadata unavailable:", str(exc)[:140], flush=True)

    unique, seen = [], {}
    for pin in pins:
        key = str(pin.get("pin_id") or pin.get("id") or pin.get("src") or "")
        if not key or is_excluded_reference(pin):
            continue
        if key in seen:
            prior = unique[seen[key]]
            for field in ("title", "description", "url", "board", "section"):
                if not prior.get(field) and pin.get(field):
                    prior[field] = pin[field]
            if prior.get("_visual_only") and (prior.get("title") or prior.get("description")):
                prior["_visual_only"] = False
            continue
        seen[key] = len(unique)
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
    return hashlib.sha256(("pinterest-archetypes-v5|" + payload).encode("utf-8")).hexdigest()[:16]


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
        valid_pins = infer_visual_tags(model, reference_vectors, valid_pins)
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
        shop_all["pinterest_archetypes"] = []
        shop_all["archetype_matching"] = {
            "status": "waiting_for_references",
            "version": 5,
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
        if (old and old.get("pinArchetypeVersion") == 5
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
                row["pinArchetypeVersion"] = 5
                row["pinArchetypeImageKey"] = pin_image_key(row.get("image"))
                completed += 1
            print(
                f"Archetype pass progress: {min(start + len(rows), len(selected))}/{len(selected)} attempted; "
                f"{completed} completed.",
                flush=True,
            )

    processed = sum(
        1 for row in photo_rows
        if row.get("pinArchetypeVersion") == 5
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
            "colors", "materials", "silhouettes", "details", "styles",
        )}
        for item in archetypes
    ]
    shop_all["archetype_matching"] = {
        "status": "complete" if pending == 0 else "pending",
        "version": 5,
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
