import pathlib
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from pinterest.archetypes import VISUAL_TAG_PROMPTS, apply_visual_tag_scores, build_section_archetypes, build_visual_archetypes
from matching import item_type


class PinterestArchetypeTests(unittest.TestCase):
    def setUp(self):
        self.pins = [
            {"pin_id": "1", "section": "On Top", "title": "Black velvet lace fitted top"},
            {"pin_id": "2", "section": "On Top", "title": "Burgundy satin lace blouse"},
            {"pin_id": "3", "section": "On Top", "title": "Black velvet lace shirt"},
            {"pin_id": "4", "section": "On Top", "title": "Black leather oversized jacket"},
            {"pin_id": "5", "section": "On Top", "title": "Charcoal distressed denim oversized jacket"},
            {"pin_id": "6", "section": "On Top", "title": "Blue denim oversized shirt"},
            {"pin_id": "7", "section": "On Top", "title": "Pink satin bow blouse"},
            {"pin_id": "8", "section": "On Top", "title": "White lace ruffle top"},
            {"pin_id": "9", "section": "Bottom Bitches", "title": "Brown suede fringe skirt"},
            {"pin_id": "10", "section": "Bottom Bitches", "title": "Tan crochet fringe skirt"},
            {"pin_id": "11", "section": "Bottom Bitches", "title": "Olive linen flowy dress"},
            {"pin_id": "12", "section": "Bottom Bitches", "title": "Pink satin bow skirt"},
            {"pin_id": "13", "section": "Bottom Bitches", "title": "White lace ruffle dress"},
            {"pin_id": "14", "section": "Bottom Bitches", "title": "Pink satin fitted dress"},
        ]

    def test_aggregates_two_or_three_vibe_archetypes_per_section(self):
        archetypes = build_section_archetypes(self.pins, max_archetypes=3)
        by_section = {}
        for item in archetypes:
            by_section.setdefault(item["section"], []).append(item)
        self.assertEqual(set(by_section), {"On Top", "Bottom Bitches"})
        self.assertEqual(len(by_section["On Top"]), 3)
        self.assertGreaterEqual(len(by_section["Bottom Bitches"]), 2)
        self.assertLessEqual(len(by_section["Bottom Bitches"]), 3)
        self.assertTrue(any(item["reference_count"] >= 2 for item in archetypes))
        self.assertTrue(all(item["descriptor"].startswith("a vintage") for item in archetypes))
        self.assertTrue(any("dark romantic" in item["vibe"] for item in by_section["On Top"]))
        self.assertTrue(any("romantic coquette" in item["vibe"] for item in by_section["Bottom Bitches"]))

    def test_visual_image_clusters_create_two_or_three_archetypes_per_section(self):
        pins = [
            {"pin_id": "a1", "section": "On Top", "title": "Black velvet lace fitted top"},
            {"pin_id": "a2", "section": "On Top", "title": "Black velvet lace blouse"},
            {"pin_id": "a3", "section": "On Top", "title": "Burgundy satin lace shirt"},
            {"pin_id": "b1", "section": "On Top", "title": "Black studded leather oversized jacket"},
            {"pin_id": "b2", "section": "On Top", "title": "Black leather oversized jacket"},
            {"pin_id": "b3", "section": "On Top", "title": "Charcoal distressed leather jacket"},
            {"pin_id": "c1", "section": "On Top", "title": "Pink satin bow blouse"},
            {"pin_id": "c2", "section": "On Top", "title": "White lace ruffle top"},
            {"pin_id": "c3", "section": "On Top", "title": "Pink satin fitted blouse"},
            {"pin_id": "d1", "section": "Twinkle Toes", "title": "Black studded leather platform boots"},
            {"pin_id": "d2", "section": "Twinkle Toes", "title": "Black leather combat boots"},
            {"pin_id": "d3", "section": "Twinkle Toes", "title": "Black leather chunky loafers"},
            {"pin_id": "e1", "section": "Twinkle Toes", "title": "Pink satin bow heels"},
            {"pin_id": "e2", "section": "Twinkle Toes", "title": "White lace ballet flats"},
            {"pin_id": "e3", "section": "Twinkle Toes", "title": "Cream satin bow pumps"},
        ]
        embeddings = np.asarray([
            [1.00, 0.00, 0.00], [0.99, 0.01, 0.00], [0.98, 0.02, 0.00],
            [0.00, 1.00, 0.00], [0.01, 0.99, 0.00], [0.02, 0.98, 0.00],
            [-1.00, 0.00, 0.00], [-0.99, 0.01, 0.00], [-0.98, 0.02, 0.00],
            [0.00, 0.00, 1.00], [0.01, 0.00, 0.99], [0.02, 0.00, 0.98],
            [0.00, 0.00, -1.00], [0.01, 0.00, -0.99], [0.02, 0.00, -0.98],
        ], dtype=np.float32)
        archetypes, centroids = build_visual_archetypes(pins, embeddings, max_archetypes=3)
        by_section = {}
        for item in archetypes:
            by_section.setdefault(item["section"], []).append(item)
        self.assertEqual(len(by_section["On Top"]), 3)
        self.assertEqual(len(by_section["Twinkle Toes"]), 2)
        self.assertTrue(all(item["reference_count"] == 3 for item in archetypes))
        self.assertEqual(centroids.shape, (5, 3))
        self.assertTrue(np.allclose(np.linalg.norm(centroids, axis=1), 1.0, atol=1e-5))
        self.assertTrue(any("dark romantic" in item["vibe"] for item in by_section["On Top"]))
        self.assertTrue(any("romantic coquette" in item["vibe"] for item in by_section["Twinkle Toes"]))

    def test_section_names_are_grouping_labels_not_garment_evidence(self):
        pin = {"section": "On Top", "title": "Something cute"}
        self.assertEqual(item_type(pin), "unknown")
        archetypes = build_section_archetypes([pin])
        self.assertEqual(archetypes, [])

    def test_archetype_ids_are_stable_and_reference_ids_are_deduplicated(self):
        pins = [self.pins[0], {**self.pins[0], "title": self.pins[0]["title"]}]
        first = build_section_archetypes(pins)
        second = build_section_archetypes(pins)
        self.assertEqual(first, second)
        self.assertEqual(first[0]["reference_count"], 2)
        self.assertEqual(first[0]["pin_ids"], ["1"])

    def test_camel_case_reference_filenames_are_normalized_into_product_categories(self):
        archetypes = build_section_archetypes([
            {"section": "Twinkle Toes", "title": "Black-Leather-KneeHigh-Boots"},
            {"section": "Bags Baby", "title": "Black-Leather-Dior-ShoulderBag-ContrastStiching"},
        ])
        shoe = next(item for item in archetypes if item["section"] == "Twinkle Toes")
        bag = next(item for item in archetypes if item["section"] == "Bags Baby")
        self.assertIn("shoe", shoe["descriptor"])
        self.assertIn("black", shoe["descriptor"])
        self.assertIn("handbag", bag["descriptor"])
        self.assertIn("leather", bag["descriptor"])

    def test_social_tags_and_affiliate_fragments_do_not_become_archetypes(self):
        pins = [
            {"section": "Pinterest feed", "title": "outfitinspo affiliate amazon shopmy"},
            {"section": "Pinterest feed", "title": "click here for more outfit inspiration"},
        ]
        self.assertEqual(build_section_archetypes(pins), [])

    def test_archetype_labels_are_attribute_based_not_numbered(self):
        archetypes = build_section_archetypes(self.pins)
        self.assertTrue(all(item["label"] and not item["label"].startswith("Archetype") for item in archetypes))

    def test_fast_matcher_marks_hints_as_version_five(self):
        source = (Path(__file__).resolve().parent.parent / "archetype_matcher.py").read_text(encoding="utf-8")
        import ast; tree = ast.parse(source); row_versions = {n.value.value for n in ast.walk(tree) if isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant) and any(isinstance(t, ast.Subscript) and isinstance(t.slice, ast.Constant) and t.slice.value == "pinArchetypeVersion" for t in n.targets)}
        meta_versions = {v.value for n in ast.walk(tree) if isinstance(n, ast.Dict) for k, v in zip(n.keys, n.values) if isinstance(k, ast.Constant) and k.value == "version" and isinstance(v, ast.Constant)}; self.assertEqual(row_versions, {5}); self.assertEqual(meta_versions, {5})
        imported = {a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for a in n.names}; self.assertIn("build_visual_archetypes", imported); self.assertIn("apply_visual_tag_scores", imported)

    def test_invalid_or_empty_metadata_does_not_create_fake_section_matches(self):
        self.assertEqual(build_section_archetypes([{}, None, "not a pin"]), [])

    def test_y2k_token_is_preserved_during_pin_normalization(self):
        archetypes = build_section_archetypes([
            {"section": "On Top", "title": "Y2K black satin top"},
            {"section": "On Top", "title": "Y2KDress black satin"},
        ])
        self.assertEqual(len(archetypes), 1)
        self.assertEqual(archetypes[0]["vibe"], "y2k")

    def test_hyphenated_detail_terms_match_after_normalization(self):
        archetypes = build_section_archetypes([
            {"section": "Bags Baby", "title": "Black silver-tone leather bag"},
            {"section": "Bottom Bitches", "title": "Gold-tone metallic mini skirt"},
        ])
        self.assertEqual(len(archetypes), 2)
        for item in archetypes:
            self.assertIn("metallic", item["descriptor"])

    def test_extra_material_patterns_contribute_to_archetype_inference(self):
        archetypes = build_section_archetypes([
            {"section": "On Top", "title": "White chiffon ruffle blouse"},
        ])
        self.assertEqual(len(archetypes), 1)
        self.assertEqual(archetypes[0]["vibe"], "romantic coquette")
        self.assertIn("chiffon", archetypes[0]["descriptor"])

    def test_section_names_collapse_separators_and_whitespace(self):
        archetypes = build_section_archetypes([
            {"pin_id": "1", "section": "On-Top", "title": "Black velvet lace top"},
            {"pin_id": "2", "section": "On--Top", "title": "Black velvet lace blouse"},
            {"pin_id": "3", "section": "On  Top", "title": "Burgundy satin lace shirt"},
        ])
        self.assertEqual(len(archetypes), 1)
        self.assertEqual(archetypes[0]["section"], "On Top")
        self.assertEqual(archetypes[0]["reference_count"], 3)

    def test_visual_tag_scores_add_color_material_and_style_attributes(self):
        pin = {"title": "", "description": "", "_visual_only": True}
        scores = np.zeros((1, len(VISUAL_TAG_PROMPTS)), dtype=np.float32)
        desired = {("colors", "black"), ("materials", "leather"),
                   ("styles", "goth"), ("details", "buckle"), ("bag_shapes", "hobo")}
        for index, (group, label, _prompt, _threshold) in enumerate(VISUAL_TAG_PROMPTS):
            if (group, label) in desired:
                scores[0, index] = 0.35
        result = apply_visual_tag_scores([pin], scores)[0]
        tagged = {label for _group, label, _prompt, _threshold in VISUAL_TAG_PROMPTS
                  if label in result["visual_tags"]}
        self.assertTrue({label for _group, label in desired}.issubset(tagged))
        self.assertFalse(result["_visual_only"])
        self.assertIn("black", result["description"])
        self.assertIn("leather", result["description"])

    def test_visual_only_reference_images_can_be_clustered(self):
        pins = [
            {"pin_id": f"visual-{index}", "section": "Outfits", "title": "",
             "description": "", "_visual_only": True}
            for index in range(4)
        ]
        vectors = np.asarray([
            [1.0, 0.0, 0.0], [0.99, 0.01, 0.0],
            [0.0, 1.0, 0.0], [0.01, 0.99, 0.0],
        ], dtype=np.float32)
        archetypes, centers = build_visual_archetypes(pins, vectors, max_archetypes=3)
        self.assertEqual(sum(item["reference_count"] for item in archetypes), 4)
        self.assertGreaterEqual(len(archetypes), 1)
        self.assertEqual(centers.shape[1], 3)

    def test_hardware_and_construction_attributes_are_exposed(self):
        archetypes = build_section_archetypes([{
            "section": "Bags Baby",
            "title": "Black leather east-west baguette hobo handbag with D-ring buckle chain hardware contrast stitching multi-pocket",
        }])
        self.assertEqual(len(archetypes), 1)
        details = set(archetypes[0]["details"])
        self.assertTrue({"buckle", "chain hardware", "contrast stitching",
                         "multi-pocket", "d-ring"}.issubset(details))
        self.assertTrue({"east-west", "hobo"}.issubset(set(archetypes[0]["bag_shapes"])))

    def test_section_archetype_labels_do_not_duplicate_vibe_words(self):
        archetypes = build_section_archetypes([
            {"section": "On Top", "title": "Y2K satin top"},
        ])
        self.assertEqual(len(archetypes), 1)
        self.assertEqual(archetypes[0]["label"].lower().split().count("y2k"), 1)


if __name__ == "__main__":
    unittest.main()
