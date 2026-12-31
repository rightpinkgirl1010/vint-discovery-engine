import unittest

import numpy as np
from PIL import Image

import matching
import vision


class FakeModel:
    def encode(self, items, **_kwargs):
        return np.array([[1.0, 0.0] if not isinstance(item, str) or "black" in item
                         else [0.0, 1.0] for item in items])


class VisionTests(unittest.TestCase):
    def test_tags_fill_only_missing_text_evidence(self):
        filled = vision.fill({"title": "1234"}, {
            "type": "handbag", "color": "brown", "material": "leather",
        })
        self.assertEqual(matching.item_type(filled), "handbag")
        self.assertIn("brown", filled["description"])
        preserved = vision.fill({"title": "black leather bag"}, {"color": "brown"})
        self.assertNotIn("brown", preserved.get("description", ""))

    def test_image_tags_read_color_and_center_crop_averages_views(self):
        encoder = vision.Encoder(FakeModel(), {"center_crop": True})
        vectors = encoder.encode([Image.new("RGB", (40, 40))])
        self.assertEqual(vectors.shape, (1, 2))
        tags = encoder.tags(vectors)
        self.assertEqual(tags[0].get("color"), "black")

    def test_calibration_maps_model_scores_to_existing_scale(self):
        encoder = vision.Encoder(FakeModel(), {
            "calibration": {"from": [0, 1], "to": [0.5, 1]},
        })
        self.assertAlmostEqual(float(encoder.calibrate(0.5)), 0.75)


    def test_visual_tags_add_silhouette_and_style_only_when_missing(self):
        filled = vision.fill({"title": "Vintage jacket"}, {
            "silhouette": "oversized", "style": "goth",
        })
        self.assertIn("oversized", filled.get("description", ""))
        self.assertIn("goth", filled.get("description", ""))

        preserved = vision.fill(
            {"title": "Oversized goth jacket"},
            {"silhouette": "cropped", "style": "boho"},
        )
        self.assertNotIn("cropped", preserved.get("description", ""))
        self.assertNotIn("boho", preserved.get("description", ""))

    def test_auxiliary_color_edge_similarity_prefers_matching_color(self):
        red = Image.new("RGB", (80, 80), (190, 20, 25))
        same_red = Image.new("RGB", (80, 80), (185, 25, 30))
        green = Image.new("RGB", (80, 80), (20, 170, 40))
        scores = vision.auxiliary_similarity([red], [same_red, green])
        self.assertEqual(scores.shape, (1, 2))
        self.assertGreater(float(scores[0, 0]), float(scores[0, 1]))
        self.assertGreaterEqual(float(scores.min()), 0.0)
        self.assertLessEqual(float(scores.max()), 1.0)


if __name__ == "__main__":
    unittest.main()
