import unittest
from pathlib import Path

from pinterest.archetypes import build_section_archetypes
from matching import item_type


class PinterestArchetypeTests(unittest.TestCase):
    def setUp(self):
        self.pins = [
            {"pin_id": "1", "section": "On Top", "title": "Vintage black lace long sleeve top"},
            {"pin_id": "2", "section": "On Top", "title": "Vintage red velvet fitted top"},
            {"pin_id": "3", "section": "On Top", "title": "Y2K black cropped satin top"},
            {"pin_id": "4", "section": "Bottom Bitches", "title": "Vintage blue denim wide leg jeans"},
            {"pin_id": "5", "section": "Bottom Bitches", "title": "Vintage black leather mini skirt"},
            {"pin_id": "6", "section": "Bottom Bitches", "title": "Y2K pink satin pleated skirt"},
        ]

    def test_builds_up_to_three_distinct_archetypes_per_section(self):
        archetypes = build_section_archetypes(self.pins, max_archetypes=3)
        by_section = {}
        for item in archetypes:
            by_section.setdefault(item["section"], []).append(item)
        self.assertEqual(set(by_section), {"On Top", "Bottom Bitches"})
        self.assertEqual(len(by_section["On Top"]), 3)
        self.assertEqual(len(by_section["Bottom Bitches"]), 3)
        self.assertTrue(all(item["reference_count"] >= 1 for item in archetypes))
        self.assertTrue(all(item["descriptor"].startswith("a product photo") for item in archetypes))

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

    def test_fast_matcher_marks_hints_as_version_two(self):
        source = (Path(__file__).resolve().parent.parent / "archetype_matcher.py").read_text(encoding="utf-8")
        self.assertIn('row["pinArchetypeVersion"] = 2', source)
        self.assertIn('"version": 2', source)

    def test_invalid_or_empty_metadata_does_not_create_fake_section_matches(self):
        self.assertEqual(build_section_archetypes([{}, None, "not a pin"]), [])


if __name__ == "__main__":
    unittest.main()
