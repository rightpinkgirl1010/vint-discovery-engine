"""Compare visual models against hand-sorted Pinterest pin folders."""
import json
import pathlib

import numpy as np
from PIL import Image, ImageOps
from sentence_transformers import SentenceTransformer

import vision

FOLDERS = ["bags-baby", "Twinkle Toes", "On-Top", "Bottom Bitches"]
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}


def precision(vectors, labels, k):
    similarities = vectors @ vectors.T
    np.fill_diagonal(similarities, -np.inf)
    nearest = np.argsort(-similarities, axis=1)[:, :k]
    return float(np.mean(labels[nearest] == labels[:, None]))


def main():
    files = [(path, name) for name in FOLDERS
             for path in sorted(pathlib.Path("Pins", name).rglob("*"))
             if path.suffix.lower() in IMAGE_SUFFIXES]
    images = [ImageOps.exif_transpose(Image.open(path)).convert("RGB") for path, _ in files]
    labels = np.array([name for _, name in files])
    clip = SentenceTransformer("clip-ViT-B-32")
    report, spreads = {}, {}
    for name, model in (("CLIP", clip), ("FashionSigLIP", vision.Marqo())):
        for crop in (False, True):
            encoder = vision.Encoder(model, {"center_crop": crop})
            vectors = _unit(encoder.encode(images))
            label = name + (" + crop" if crop else "")
            report[label] = {"top1": precision(vectors, labels, 1),
                             "top5": precision(vectors, labels, 5)}
            similarities = vectors @ vectors.T
            np.fill_diagonal(similarities, -np.inf)
            spreads[label] = np.quantile(similarities[np.isfinite(similarities)],
                                         np.linspace(0, 1, 21)).round(4).tolist()
    print(f"{len(files)} labeled pins. Share of nearest neighbours from the same folder:")
    for label, scores in report.items():
        print(f"  {label:22} top1 {scores['top1']:.1%}   top5 {scores['top5']:.1%}")
    if "FashionSigLIP + crop" in spreads:
        config = {"model": vision.MARQO, "center_crop": True, "image_tags": True,
                  "calibration": {"from": spreads["FashionSigLIP + crop"],
                                  "to": spreads["CLIP + crop"]}}
        print("\nIf FashionSigLIP + crop scores higher, put this in data/matching_config.json:\n"
              + json.dumps(config))


def _unit(vectors):
    vectors = np.asarray(vectors)
    return vectors / np.maximum(np.linalg.norm(vectors, axis=-1, keepdims=True), 1e-12)


if __name__ == "__main__":
    main()
