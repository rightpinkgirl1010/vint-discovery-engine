"""Image-to-image ranking for public estate-sale gallery photos.

The output is a discovery aid only. CLIP similarity is not item identity,
brand recognition, authentication, appraisal, or proof that an item is present.
"""
from __future__ import annotations

import datetime as dt
import math
import numpy as np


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
            matches.append({
                "reference_id": str(pin.get("pin_id") or pin.get("id") or src),
                "reference_image": src,
                "reference_title": str(pin.get("title") or pin.get("description") or "").strip()[:180],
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
