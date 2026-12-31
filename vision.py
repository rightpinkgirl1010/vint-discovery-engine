"""Better photo evidence for matching, with a selectable model and center-crop view."""
import json
import pathlib

import numpy as np
from PIL import Image

import matching

CONFIG = pathlib.Path(__file__).with_name("data") / "matching_config.json"
MARQO = "Marqo/marqo-fashionSigLIP"
TAGS = {
    "color": ["black", "brown", "tan", "red", "burgundy", "white", "cream",
              "pink", "blue", "green", "gray"],
    "material": ["leather", "suede", "denim", "lace", "knit", "nylon", "satin", "fur"],
    "pattern": ["solid", "floral", "plaid", "striped", "leopard"],
    # Visual attributes already understood by matching.py. These are inferred
    # from the photo, not copied from the Pinterest board or section name.
    "silhouette": ["oversized", "cropped", "fitted", "boxy", "longline",
                   "wide leg", "flare", "mini", "midi", "maxi", "wrap", "puffer"],
    "style": ["y2k", "goth", "boho", "grunge", "punk", "western",
              "preppy", "minimalist"],
}
TYPES = {
    "handbag": "a handbag",
    "shoe": "a pair of shoes or boots",
    "pants": "pants or jeans",
    "skirt": "a skirt",
    "dress": "a dress",
    "top": "a top or shirt",
    "jacket": "a jacket or coat",
    "": "a person wearing a full outfit",
}


def settings():
    try:
        return json.loads(CONFIG.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def signature(config=None):
    return json.dumps(settings() if config is None else config, sort_keys=True)


def _unit(vectors):
    vectors = np.asarray(vectors)
    return vectors / np.maximum(np.linalg.norm(vectors, axis=-1, keepdims=True), 1e-12)


def centre(image):
    width, height = image.size
    return image.crop((int(width * 0.15), int(height * 0.15),
                       int(width * 0.85), int(height * 0.85)))


def _auxiliary_descriptor(image):
    """Cheap, independent color/edge descriptor; uses only existing Pillow/numpy deps."""
    if not isinstance(image, Image.Image):
        raise TypeError("visual descriptor expects a PIL image")
    view = centre(image.convert("RGB")).resize((48, 48))
    hsv = np.asarray(view.convert("HSV"), dtype=np.uint8)
    color_parts = []
    for channel, bins in ((0, 12), (1, 4), (2, 4)):
        hist = np.histogram(hsv[:, :, channel], bins=bins, range=(0, 256))[0]
        hist = hist.astype(np.float32)
        color_parts.append(hist / max(float(hist.sum()), 1.0))

    gray = np.asarray(view.convert("L"), dtype=np.float32) / 255.0
    gx = np.diff(gray, axis=1, append=gray[:, -1:])
    gy = np.diff(gray, axis=0, append=gray[-1:, :])
    magnitude = np.hypot(gx, gy)
    angle = np.mod(np.arctan2(gy, gx), np.pi)
    edges = np.histogram(angle, bins=8, range=(0, np.pi), weights=magnitude)[0]
    edges = edges.astype(np.float32)
    edges /= max(float(edges.sum()), 1e-12)
    return np.concatenate((*color_parts, edges))


def auxiliary_similarity(listing_images, reference_images):
    """Return pairwise color/edge similarity in [0, 1], without another ML model."""
    if not listing_images or not reference_images:
        return np.zeros((len(listing_images), len(reference_images)), dtype=np.float32)
    left = np.stack([_auxiliary_descriptor(image) for image in listing_images])
    right = np.stack([_auxiliary_descriptor(image) for image in reference_images])
    # Each color histogram is independently normalized; edge histograms sum to one.
    color = np.minimum(left[:, None, :20], right[None, :, :20]).sum(axis=2) / 3.0
    edge = np.minimum(left[:, None, 20:], right[None, :, 20:]).sum(axis=2)
    return np.clip(0.78 * color + 0.22 * edge, 0.0, 1.0).astype(np.float32)


class Marqo:
    def __init__(self):
        import open_clip
        import torch

        self.torch = torch
        name = f"hf-hub:{MARQO}"
        self.model, _, self.preprocess = open_clip.create_model_and_transforms(name)
        self.tokenizer = open_clip.get_tokenizer(name)
        self.model.eval()

    def encode(self, items, **_kwargs):
        vectors = []
        with self.torch.no_grad():
            for start in range(0, len(items), 32):
                part = items[start:start + 32]
                if isinstance(part[0], str):
                    tokens = self.tokenizer(part)
                    vectors.append(self.model.encode_text(tokens).cpu().numpy())
                else:
                    batch = self.torch.stack([self.preprocess(item) for item in part])
                    vectors.append(self.model.encode_image(batch).cpu().numpy())
        return _unit(np.concatenate(vectors))


class Encoder:
    def __init__(self, base, config):
        self.base, self.config = base, config
        self.crop = bool(config.get("center_crop"))
        self.torch = getattr(base, "torch", None)

    def encode(self, items, **kwargs):
        vectors = _unit(self.base.encode(items, **kwargs))
        if not self.crop or not items or isinstance(items[0], str):
            return vectors
        cropped = _unit(self.base.encode([centre(image) for image in items], **kwargs))
        return _unit(vectors + cropped)

    def calibrate(self, scores):
        table = self.config.get("calibration")
        if not table:
            return scores
        return np.interp(scores, table["from"], table["to"])

    def tags(self, vectors):
        groups = {"type": list(TYPES), **TAGS}
        result = [{} for _ in vectors]
        for name, words in groups.items():
            prompts = [f"a photo of {TYPES[word]}" if name == "type"
                       else f"a {word} fashion item" for word in words]
            text = _unit(np.asarray(self.base.encode(prompts)))
            logits = 100 * np.asarray(vectors) @ text.T
            logits -= logits.max(axis=1, keepdims=True)
            probs = np.exp(logits)
            probs /= probs.sum(axis=1, keepdims=True)
            for row, probability in zip(result, probs):
                best = int(probability.argmax())
                threshold = {
                    "type": 0.7, "color": 0.5, "material": 0.5,
                    "pattern": 0.5, "silhouette": 0.52, "style": 0.58,
                }.get(name, 0.5)
                if probability[best] >= threshold and words[best] not in ("", "solid"):
                    row[name] = words[best]
        return result


def prepare(model):
    config = settings()
    if config.get("model") == MARQO:
        try:
            return Encoder(Marqo(), config)
        except Exception as exc:
            print(f"::warning::FashionSigLIP unavailable, using CLIP: {exc}", flush=True)
            config = {**config, "model": "clip-ViT-B-32", "calibration": None}
    return Encoder(model, config)


def fill(record, tags, kind=matching.item_type):
    result = dict(record)
    if tags.get("type") and kind(result) == "unknown":
        result["title"] = f"{result.get('title', '')} {tags['type']}".strip()

    extra = []
    for name, patterns in (
        ("color", matching._COLOR_PATTERNS),
        ("material", matching._MATERIAL_PATTERNS),
        ("pattern", matching._PATTERN_PATTERNS),
        ("silhouette", matching._SILHOUETTE_PATTERNS),
        ("style", matching._STYLE_PATTERNS),
    ):
        if not tags.get(name):
            continue
        existing = matching._extract(result, patterns)
        # "Vintage" is a broad age/aesthetic descriptor, not a competing
        # style. Keep it while still allowing a more specific visual style
        # such as goth, grunge, or boho to be added.
        if name == "style":
            existing.discard("vintage")
        if not existing:
            extra.append(tags[name])

    if extra:
        result["description"] = " ".join(
            [str(result.get("description") or "").strip(), *extra]
        ).strip()
    return result


def tag_pins(encoder, pins, vectors):
    if encoder.config.get("image_tags"):
        for pin, tags in zip(pins, encoder.tags(vectors)):
            pin.update(fill(pin, tags, matching.pin_type))
