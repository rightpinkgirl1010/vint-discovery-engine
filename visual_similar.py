"""Find look-alike listings from their photos (any category), using Marqo-FashionSigLIP (Apache-2.0)."""
import hashlib, io, json, pathlib
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import requests
from PIL import Image

LISTINGS = pathlib.Path("data/listings.json")
OUT = pathlib.Path("data/visual_similar.json")
CACHE = pathlib.Path(".visual_cache")
MAX_BYTES = 8_000_000

def views(img):
    """Whole photo, centre, and four overlapping close-ups so hardware and trim count."""
    w, h = img.size
    cw, ch = int(w * .6), int(h * .6)
    boxes = [(0, 0), (w - cw, 0), (0, h - ch), (w - cw, h - ch), ((w - cw) // 2, (h - ch) // 2)]
    return [img] + [img.crop((x, y, x + cw, y + ch)) for x, y in boxes]

def load_model():
    import open_clip, torch
    model, _, prep = open_clip.create_model_and_transforms("hf-hub:Marqo/marqo-fashionSigLIP")
    model.eval()
    def embed(images):
        with torch.no_grad():
            v = model.encode_image(torch.stack([prep(i) for i in images]))
            return (v / v.norm(dim=-1, keepdim=True)).numpy()
    return embed

def fetch(url):
    if not url.startswith("https://"):
        return None
    try:
        with requests.get(url, timeout=20, stream=True) as r:
            r.raise_for_status()
            data = r.raw.read(MAX_BYTES + 1, decode_content=True)
        if len(data) > MAX_BYTES:
            return None
        return Image.open(io.BytesIO(data)).convert("RGB")
    except Exception as err:
        print("skip", url[:80], type(err).__name__)
        return None

def rank(vectors, top=6):
    """vectors: (items, views, size). Shortlist on the whole photo, then compare close-ups."""
    whole = vectors[:, 0] @ vectors[:, 0].T
    result = []
    for i in range(len(vectors)):
        scored = []
        for j in np.argsort(-whole[i])[:80]:
            if j == i or whole[i, j] > .995:  # same photo, not a recommendation
                continue
            detail = np.sort((vectors[i, 1:] @ vectors[j, 1:].T).max(axis=1))[-3:].mean()
            scored.append((float(.65 * whole[i, j] + .35 * detail), int(j)))
        result.append(sorted(scored, reverse=True)[:top])
    return result

def small(url):
    # Shopify can send a smaller copy, which downloads and decodes faster.
    if "cdn.shopify.com" in url and "width=" not in url:
        return url + ("&" if "?" in url else "?") + "width=600"
    return url

def cached(photo):
    return CACHE / (hashlib.sha1(photo.encode()).hexdigest() + ".npy")

def main(embed=None, get=fetch, batch=16):
    rows = json.loads(LISTINGS.read_text(encoding="utf-8-sig"))["listings"]
    CACHE.mkdir(exist_ok=True)
    items = {}
    for row in rows:
        url = row.get("url") or row.get("link") or ""
        photo = row.get("image") or row.get("image_url") or (row.get("images") or [""])[0]
        if url and photo:
            items.setdefault(url, photo)
    new = list(dict.fromkeys(p for p in items.values() if not cached(p).exists()))
    print(f"{len(items)} photos, {len(new)} new")

    def prepare(photo):
        img = get(small(photo))
        return photo, views(img) if img else None

    # Download several at once, then give the model one large batch at a time.
    with ThreadPoolExecutor(max_workers=8) as pool:
        for start in range(0, len(new), batch):
            ready = [(p, v) for p, v in pool.map(prepare, new[start:start + batch]) if v]
            if not ready:
                continue
            embed = embed or load_model()
            out = embed([img for _, v in ready for img in v])
            for k, (photo, v) in enumerate(ready):
                np.save(cached(photo), out[k * len(v):(k + 1) * len(v)].astype("float32"))

    keys = [u for u, p in items.items() if cached(p).exists()]
    if not keys:
        raise SystemExit("No photos could be read; keeping the previous results.")
    ranked = rank(np.stack([np.load(cached(items[u])) for u in keys]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({keys[i]: [[keys[j], round(s, 3)] for s, j in r] for i, r in enumerate(ranked)},
                              separators=(",", ":")), encoding="utf-8")
    print(f"Compared {len(keys)} photos of {len(rows)} listings")

if __name__ == "__main__":
    main()
