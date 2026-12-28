import unittest

import numpy as np

from visual_attributes import attribute_prompt_catalog, predict_visual_attributes


class VisualAttributeTests(unittest.TestCase):
    def test_predicts_category_and_multiple_close_visual_attributes(self):
        catalog = attribute_prompt_catalog()
        index = {(dimension, label): i for i, (dimension, label, _) in enumerate(catalog)}
        prompts = np.eye(len(catalog), dtype=np.float32)
        image = np.zeros((1, len(catalog)), dtype=np.float32)
        image[0, index[("category", "outerwear")]] = .31
        image[0, index[("color", "red")]] = .32
        image[0, index[("color", "blue")]] = .30
        image[0, index[("color", "green")]] = .22
        image[0, index[("material", "knit")]] = .29
        image[0, index[("material", "leather")]] = .20
        image[0, index[("silhouette", "oversized")]] = .28
        image[0, index[("pattern", "stripe")]] = .27
        image[0, index[("style", "70s")]] = .26

        result = predict_visual_attributes(image, prompts, catalog)[0]
        self.assertEqual(result["category"], ["outerwear"])
        self.assertEqual(set(result["color"]), {"red", "blue"})
        self.assertEqual(result["material"], ["knit"])
        self.assertEqual(result["silhouette"], ["oversized"])
        self.assertEqual(result["pattern"], ["stripe"])
        self.assertEqual(result["style"], ["70s"])

    def test_omits_low_confidence_attribute_guesses(self):
        catalog = attribute_prompt_catalog()
        prompts = np.eye(len(catalog), dtype=np.float32)
        image = np.zeros((1, len(catalog)), dtype=np.float32)
        result = predict_visual_attributes(image, prompts, catalog)[0]
        self.assertNotIn("category", result)
        self.assertNotIn("color", result)

    def test_rejects_mismatched_embedding_dimensions(self):
        with self.assertRaises(ValueError):
            predict_visual_attributes([[1, 0]], [[1, 0, 0]], attribute_prompt_catalog())


if __name__ == "__main__":
    unittest.main()
