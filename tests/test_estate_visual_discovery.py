import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from estate_visual_discovery import _is_public_image_url, build_visual_snapshot, infer_visual_tags, rank_estate_photo_matches, run
from pinterest.archetypes import VISUAL_TAG_PROMPTS


class EstateVisualDiscoveryTests(unittest.TestCase):
    def test_ranks_sale_photos_against_reference_images(self):
        pins = [
            {"id": "bag", "src": "Pins/Bags/bag.jpg", "section": "Bags Baby", "title": "Brown shoulder bag"},
            {"id": "shoe", "src": "Pins/Shoes/shoe.jpg", "section": "Twinkle Toes", "title": "Black boots"},
        ]
        refs = np.asarray([[1, 0], [0, 1]], dtype=np.float32)
        photos = [{"sale_id": "sale-1", "sale_title": "Estate sale", "photo_url": "https://example.com/photo.jpg", "vector": [0.99, 0.01], "visual_tags": ["black", "leather"]}]
        result = rank_estate_photo_matches(photos, refs, pins)
        self.assertEqual(result[0]["sale_id"], "sale-1")
        self.assertEqual(result[0]["visual_tags"], ["black", "leather"])
        self.assertEqual(len(result[0]["matches"][0]["reference_id"]), 12)
        self.assertNotEqual(result[0]["matches"][0]["reference_id"], "bag")
        self.assertGreater(result[0]["matches"][0]["similarity"], result[0]["matches"][1]["similarity"])
        self.assertIn("not identity", result[0]["matches"][0]["interpretation"])
        self.assertNotIn("reference_image", result[0]["matches"][0])
        self.assertNotIn("reference_title", result[0]["matches"][0])

    def test_skips_zero_vectors_and_empty_references(self):
        pins = [{"id": "ref", "src": "Pins/ref.jpg"}]
        refs = np.asarray([[1, 0]], dtype=np.float32)
        self.assertEqual(rank_estate_photo_matches([{"vector": [0, 0]}], refs, pins), [])
        self.assertEqual(rank_estate_photo_matches([{"vector": [1, 0]}], np.empty((0, 2)), []), [])

    def test_extracts_conservative_visual_attribute_tags(self):
        width = len(VISUAL_TAG_PROMPTS)
        text_vectors = np.eye(width, dtype=np.float32)
        image_vectors = np.zeros((1, width), dtype=np.float32)
        image_vectors[0, 0] = 0.95
        tags = infer_visual_tags(image_vectors, text_vectors)
        self.assertEqual(len(tags), 1)
        self.assertIn("black", tags[0])

    def test_rejects_embedding_dimension_mismatch(self):
        with self.assertRaises(ValueError):
            rank_estate_photo_matches([{"vector": [1, 0, 0]}], np.asarray([[1, 0]]), [{"src": "ref"}])

    def test_rejects_private_or_non_http_image_urls(self):
        for url in (
            "http://127.0.0.1/image.jpg",
            "http://10.0.0.4/image.jpg",
            "http://169.254.169.254/latest/meta-data",
            "http://localhost/image.jpg",
            "file:///etc/passwd",
            "https://images.example.com/item.jpg?token=secret",
        ):
            self.assertFalse(_is_public_image_url(url), url)

    def test_final_pass_reads_reference_cache_without_gallery_photos(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            input_path = root / "estate.json"
            input_path.write_text(json.dumps({"events": []}), encoding="utf-8")
            cache_path = root / "references.npz"
            np.savez_compressed(
                cache_path,
                reference_vectors=np.asarray([[1, 0]], dtype=np.float32),
                visual_prompt_vectors=np.asarray([[1, 0]], dtype=np.float32),
                reference_pins_json=np.asarray(json.dumps([{"id": "r", "src": "Pins/ref.jpg"}])),
                reference_key=np.asarray("test-key"),
            )
            output_path = root / "visual.json"
            run(str(input_path), str(cache_path), str(output_path))
            payload = json.loads(output_path.read_text(encoding="utf-8"))
            self.assertEqual(payload["status"], "no_comparable_photos")
            self.assertEqual(payload["reference_count"], 1)

    def test_snapshot_disclaims_identity_and_probability(self):
        snapshot = build_visual_snapshot(
            [{"sale_id": "s", "photo_url": "https://example.com/a.jpg", "vector": [1, 0]}],
            np.asarray([[1, 0]], dtype=np.float32),
            [{"id": "r", "src": "Pins/ref.jpg"}],
            "ref-key",
            updated="2026-12-30T00:00:00Z",
        )
        self.assertEqual(snapshot["method"], "clip-image-to-image-v1")
        self.assertEqual(snapshot["matched_photo_count"], 1)
        self.assertIn("not a probability", snapshot["caveat"])


if __name__ == "__main__":
    unittest.main()
