"""Image-to-image ranking for public estate-sale gallery photos.

The output is a discovery aid only. CLIP similarity is not item identity,
brand recognition, authentication, appraisal, or proof that an item is present.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import io
import json
import math
import hashlib
import ipaddress
import socket
from functools import lru_cache
from pathlib import Path
from urllib.parse import parse_qsl, urlparse

import numpy as np
import requests



ROOT = Path(__file__).resolve().parent
MAX_SALE_PHOTOS = 240
USER_AGENT = "AtticRadar/1.0 (public estate-sale visual research)"


@lru_cache(maxsize=256)
def _is_public_host(host):
    if not host or host.lower() == "localhost" or host.lower().endswith((".localhost", ".local")):
        return False
    try:
        return ipaddress.ip_address(host).is_global
    except ValueError:
        try:
            addresses = {
                ipaddress.ip_address(info[4][0])
                for info in socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
            }
        except (OSError, ValueError):
            return False
        return bool(addresses) and all(address.is_global for address in addresses)


def _is_public_image_url(value):
    try:
        parsed = urlparse(str(value or ""))
        sensitive = {"token", "access_token", "api_key", "apikey", "key", "sig", "signature", "auth", "authorization"}
        if any(name.lower() in sensitive for name, _ in parse_qsl(parsed.query, keep_blank_values=True)):
            return False
        return parsed.scheme in ("http", "https") and bool(parsed.hostname) and _is_public_host(parsed.hostname)
    except ValueError:
        return False


def _photo_urls(event):
    raw = event.get("photos") or event.get("images") or event.get("image_urls") or event.get("photo_urls") or []
    if isinstance(raw, str):
        raw = [raw]
    output = []
    for item in raw if isinstance(raw, list) else []:
        if isinstance(item, dict):
            item = next((item.get(key) for key in ("url", "image_url", "src", "original", "large", "thumbnail") if item.get(key)), "")
        value = str(item or "").strip()
        if _is_public_image_url(value) and value not in output:
            output.append(value)
    return output


def _open_public_image(url):
    from PIL import Image, ImageOps
    if not _is_public_image_url(url):
        raise ValueError("Only public HTTP(S) image hosts may be fetched")
    limit = 15 * 1024 * 1024
    with requests.get(
        url, timeout=(5, 12), allow_redirects=False, stream=True,
        headers={"User-Agent": USER_AGENT, "Accept": "image/*"},
    ) as response:
        if 300 <= response.status_code < 400:
            raise ValueError("Image redirects are not followed")
        response.raise_for_status()
        declared_size = response.headers.get("Content-Length")
        if declared_size and int(declared_size) > limit:
            raise ValueError("Image payload exceeds the 15 MB processing limit")
        chunks, total = [], 0
        for chunk in response.iter_content(chunk_size=64 * 1024):
            if not chunk:
                continue
            total += len(chunk)
            if total > limit:
                raise ValueError("Image payload exceeds the 15 MB processing limit")
            chunks.append(chunk)
        payload = b"".join(chunks)
    if not payload:
        raise ValueError("Image payload is empty")
    with Image.open(io.BytesIO(payload)) as image:
        return ImageOps.contain(image.convert("RGB"), (512, 512)).copy()


def run(input_path="data/estate_intelligence.json",
        reference_cache=".cache/estate_visual_reference_vectors.npz",
        output_path="data/estate_visual_discovery.json"):
    """Run the final sale-gallery pass after current sale snapshots are refreshed."""
    input_file = ROOT / input_path
    cache_file = ROOT / reference_cache
    output_file = ROOT / output_path
    try:
        estate = json.loads(input_file.read_text(encoding="utf-8-sig"))
        events = estate.get("events") or []
    except (OSError, ValueError, TypeError):
        events = []
    photo_rows, seen = [], set()
    for event in events if isinstance(events, list) else []:
        if not isinstance(event, dict):
            continue
        sale_id = str(event.get("id") or event.get("url") or event.get("title") or "")
        for photo_url in _photo_urls(event):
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
    photo_rows = photo_rows[:MAX_SALE_PHOTOS]

    if not cache_file.exists():
        payload = build_visual_snapshot([], np.empty((0, 0)), [], "", limit=3)
        payload.update({"status": "waiting_for_reference_cache", "photo_count": len(photo_rows)})
        _write_snapshot(output_file, payload)
        print("Estate Visual Discovery skipped: Pinterest reference cache is not available.")
        return 0

    with np.load(cache_file, allow_pickle=False) as cached:
        reference_vectors = np.asarray(cached["reference_vectors"], dtype=np.float32)
        reference_pins = json.loads(str(cached["reference_pins_json"].item()))
        reference_key = str(cached["reference_key"].item())
        visual_prompt_vectors = np.asarray(cached["visual_prompt_vectors"], dtype=np.float32)

    previous = {}
    try:
        old = json.loads(output_file.read_text(encoding="utf-8-sig"))
        if old.get("reference_key") == reference_key:
            previous = {
                (str(item.get("sale_id") or ""), str(item.get("photo_url") or "")): item
                for item in old.get("matches", []) if isinstance(item, dict)
            }
    except (OSError, ValueError, TypeError):
        pass
    todo = [row for row in photo_rows if (row["sale_id"], row["photo_url"]) not in previous]
    new_matches = []
    if todo and len(reference_vectors) and reference_pins:
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer("clip-ViT-B-32")
        for start in range(0, len(todo), 32):
            batch = todo[start:start + 32]
            images, valid_rows = [], []
            with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
                futures = {pool.submit(_open_public_image, row["photo_url"]): row for row in batch}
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
            tags = infer_visual_tags(vectors, visual_prompt_vectors)
            rows_with_vectors = [{**row, "vector": vector, "visual_tags": visual_tags} for row, vector, visual_tags in zip(valid_rows, vectors, tags)]
            new_matches.extend(rank_estate_photo_matches(rows_with_vectors, reference_vectors, reference_pins, limit=3))
            print(f"Estate Visual Discovery: {min(start + len(batch), len(todo))}/{len(todo)} sale photos attempted.", flush=True)

    current_keys = {(row["sale_id"], row["photo_url"]) for row in photo_rows}
    matches = list(previous.values()) + new_matches
    matches = [item for item in matches if (str(item.get("sale_id") or ""), str(item.get("photo_url") or "")) in current_keys]
    matches.sort(key=lambda item: (str(item.get("sale_title") or "").casefold(), str(item.get("photo_url") or "")))
    payload = {
        "updated": dt.datetime.now(dt.timezone.utc).isoformat(),
        "method": "clip-image-to-image-v1",
        "reference_key": reference_key,
        "reference_count": len(reference_pins),
        "photo_count": len(photo_rows),
        "matched_photo_count": len(matches),
        "status": "complete" if matches else "no_comparable_photos",
        "matches": matches,
        "caveat": (
            "Similarity ranks visual resemblance between source sale photos and Pinterest reference "
            "images. It is not a probability, exact-item match, brand identification, authentication, "
            "appraisal, or confirmation of availability."
        ),
    }
    _write_snapshot(output_file, payload)
    print(f"Estate Visual Discovery saved: {len(matches)} comparisons from {len(photo_rows)} public sale photos.", flush=True)
    return 0


def _write_snapshot(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


def infer_visual_tags(image_vectors, text_vectors):
    """Return conservative CLIP color/material/silhouette/style tags per image."""
    from pinterest.archetypes import apply_visual_tag_scores

    images = np.asarray(image_vectors, dtype=np.float32)
    prompts = np.asarray(text_vectors, dtype=np.float32)
    if images.ndim != 2 or prompts.ndim != 2 or images.shape[1] != prompts.shape[1]:
        raise ValueError("Image and visual-prompt embeddings must be compatible matrices")
    if not len(images):
        return []
    tagged = apply_visual_tag_scores(
        [{} for _ in range(len(images))],
        images @ prompts.T,
    )
    return [list(row.get("visual_tags") or []) for row in tagged]


def rank_estate_photo_matches(photo_rows, reference_vectors, reference_pins, limit=3):
    """Rank each sale photo against Pinterest reference images by cosine similarity.

    Both embedding matrices must already be L2-normalized. The function does not
    interpret similarity as a probability and preserves source URLs unchanged.
    """
    refs = np.asarray(reference_vectors, dtype=np.float32)
    if refs.ndim != 2 or len(refs) != len(reference_pins):
        raise ValueError("Reference vectors must align with Pinterest reference metadata")
    if not len(refs):
        return []
    output = []
    for row in photo_rows:
        vector = np.asarray(row.get("vector"), dtype=np.float32).reshape(-1)
        if vector.shape[0] != refs.shape[1]:
            raise ValueError("Sale-photo and Pinterest embedding dimensions must agree")
        if not np.all(np.isfinite(vector)):
            continue
        norm = float(np.linalg.norm(vector))
        if norm <= 0:
            continue
        scores = (refs @ (vector / norm)).reshape(-1)
        order = np.argsort(scores)[::-1][:max(1, min(int(limit), 10))]
        matches = []
        for index in order:
            pin = reference_pins[int(index)]
            src = str(pin.get("src") or "").strip()
            if not src:
                continue
            score = float(scores[int(index)])
            if not math.isfinite(score):
                continue
            opaque_id = hashlib.sha256(
                str(pin.get("pin_id") or pin.get("id") or src).encode("utf-8")
            ).hexdigest()[:12]
            matches.append({
                "reference_id": opaque_id,
                "reference_section": str(pin.get("section") or pin.get("board") or "Pinterest"),
                "similarity": round(score, 4),
                "interpretation": "relative image resemblance; not identity or authentication",
            })
        if matches:
            output.append({
                "sale_id": str(row.get("sale_id") or ""),
                "sale_title": str(row.get("sale_title") or "Public sale"),
                "sale_url": str(row.get("sale_url") or ""),
                "photo_url": str(row.get("photo_url") or ""),
                "visual_tags": [str(tag) for tag in (row.get("visual_tags") or [])],
                "matches": matches,
            })
    return output


def build_visual_snapshot(photo_rows, reference_vectors, reference_pins,
                          reference_key, updated=None, limit=3):
    """Create a JSON-ready snapshot for the Visual Discovery Lab."""
    matches = rank_estate_photo_matches(
        photo_rows, reference_vectors, reference_pins, limit=limit
    )
    return {
        "updated": updated or dt.datetime.now(dt.timezone.utc).isoformat(),
        "method": "clip-image-to-image-v1",
        "reference_key": str(reference_key or ""),
        "reference_count": len(reference_pins),
        "photo_count": len(photo_rows),
        "matched_photo_count": len(matches),
        "matches": matches,
        "caveat": (
            "Similarity ranks visual resemblance between source sale photos and Pinterest "
            "reference images. It is not a probability, exact-item match, brand identification, "
            "authentication, appraisal, or confirmation of availability."
        ),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default="data/estate_intelligence.json")
    parser.add_argument("--reference-cache", default=".cache/estate_visual_reference_vectors.npz")
    parser.add_argument("--output", default="data/estate_visual_discovery.json")
    args = parser.parse_args()
    raise SystemExit(run(args.input, args.reference_cache, args.output))
