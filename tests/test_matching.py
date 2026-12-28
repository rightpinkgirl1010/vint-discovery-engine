import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from matching import calibrated_similarity, item_type, is_mystery_bundle, rank_pin_matches


PINS = [
    {"src": "Pins/bags-baby/a.jpg", "url": "", "board": "bags-baby"},
    {"src": "Pins/Twinkle Toes/b.jpg", "url": "", "board": "Twinkle Toes"},
    {"src": "Pins/On-Top/c.jpg", "url": "", "board": "On-Top"},
]


class MatchingTests(unittest.TestCase):
    def test_mystery_bundles_are_rejected_but_vague_item_titles_are_allowed(self):
        rejected = [
            {"title": "Mystery clothing bundle"},
            {"title": "Surprise box of vintage accessories"},
            {"title": "Grab bag - contents are a surprise"},
            {"title": "Random shoes lot", "description": "You get what you get"},
        ]
        accepted = [
            {"title": "Purse"},
            {"title": "Black shoes"},
            {"title": "Oxblood jacket"},
            {"title": "Vintage clothing lot", "description": "Includes the pictured jacket, skirt and blouse"},
            {"title": "Random House - vintage leather purse"},
            {"title": "Vintage grab bag", "description": "Includes two purses, a leather belt, and a silk scarf."},
            {"title": "Mystery clothing bundle", "description": "Contents: denim jacket, floral skirt, and wool sweater."},
            {"title": "Bulk jewelry lot", "description": "Includes necklaces, bracelets, rings, and earrings."},
        ]
        for row in rejected:
            self.assertTrue(is_mystery_bundle(row), row)
        for row in accepted:
            self.assertFalse(is_mystery_bundle(row), row)

    def test_grab_bags_and_bulk_lots_are_kept_when_contents_are_documented(self):
        documented = [
            {"title": "Vintage grab bag", "description": "Includes two purses, a leather belt, and a silk scarf."},
            {"title": "Mystery clothing bundle", "description": "Contents: denim jacket, floral skirt, and wool sweater."},
            {"title": "Bulk jewelry lot", "description": "Includes necklaces, bracelets, rings, and earrings."},
        ]
        for row in documented:
            self.assertFalse(is_mystery_bundle(row), row)

    def test_grab_bag_without_documented_contents_is_rejected(self):
        self.assertTrue(is_mystery_bundle({"title": "Vintage grab bag", "description": "See photos for surprise items."}))

    def test_legacy_sort_threshold_and_limit_without_listing_context(self):
        matches = rank_pin_matches([0.81, 0.95, 0.90], PINS)
        self.assertEqual([m["board"] for m in matches],
                         ["Twinkle Toes", "On-Top", "bags-baby"])
        self.assertEqual(len(rank_pin_matches([0.74, 0.739, 0.9], PINS)), 3)
        self.assertEqual(len(rank_pin_matches([.99, .98, .97], PINS, limit=2)), 2)
        self.assertEqual(len(rank_pin_matches([.5, .4, .3], PINS)), 3)

    def test_low_visual_scores_are_retained_but_stay_low(self):
        listing = {"title": "Unbranded vintage item"}
        matches = rank_pin_matches([0.08, 0.04, 0.02], PINS, listing=listing)
        self.assertEqual(len(matches), 3)
        self.assertLess(matches[-1]["sim"], 0.10)

    def test_pinterest_section_names_help_identify_item_type(self):
        self.assertEqual(item_type({"title": "Leather shoulder bag", "section": "Bags Baby"}), "handbag")
        self.assertEqual(item_type({"title": "Vintage denim", "section": "Bottom Bitches"}), "pants")

    def test_specific_item_types_are_detected(self):
        self.assertEqual(item_type({"title": "Vintage brown leather shoulder bag"}), "handbag")
        self.assertEqual(item_type({"title": "Oversized brown leather trench coat"}), "coat")
        self.assertEqual(item_type({"title": "Chunky black leather loafers"}), "shoe")

    def test_same_model_and_brand_can_reach_90_to_95(self):
        listing = {"title": "Vintage Coach Soho leather shoulder bag", "brand": "Coach", "model": "Soho"}
        pin = {"src": "bag.jpg", "board": "Bags Baby", "title": "Coach Soho shoulder bag", "brand": "Coach", "model": "Soho"}
        score = calibrated_similarity(.94, listing, pin)
        self.assertGreaterEqual(score, .90)
        self.assertLessEqual(score, .95)

    def test_same_type_style_only_does_not_get_same_model_score(self):
        listing = {"title": "Vintage brown leather shoulder bag", "brand": "Coach"}
        pin = {"src": "bag.jpg", "board": "Bags Baby", "title": "Brown leather hobo bag", "brand": "Dooney"}
        self.assertLess(calibrated_similarity(.99, listing, pin), .90)

    def test_similar_model_words_from_different_brands_do_not_get_same_model_score(self):
        listing = {"title": "Michael Kors Jet Set shoulder bag", "brand": "Michael Kors"}
        pin = {"src": "bag.jpg", "board": "Bags Baby", "title": "Coach Jet Set shoulder bag", "brand": "Coach"}
        self.assertLess(calibrated_similarity(.99, listing, pin), .90)

    def test_missing_brand_and_model_metadata_stays_conservative(self):
        listing = {"title": "Vintage Jet Set shoulder bag"}
        pin = {"src": "bag.jpg", "board": "Bags Baby", "title": "Jet Set shoulder bag"}
        self.assertLess(calibrated_similarity(.99, listing, pin), .90)

    def test_color_and_material_variations_do_not_block_model_identity(self):
        listing = {"title": "Coach Soho shoulder bag brown leather", "brand": "Coach", "model": "Soho"}
        pin = {"src": "bag.jpg", "board": "Bags Baby", "title": "Coach Soho shoulder bag black suede", "brand": "Coach", "model": "Soho"}
        self.assertGreaterEqual(calibrated_similarity(.93, listing, pin), .90)

    def test_cross_type_similarity_never_exceeds_50_percent(self):
        listing = {"title": "Vintage brown leather shoulder bag"}
        pin = {"src": "pants.jpg", "board": "On-Top", "name": "Brown wide-leg pants"}
        self.assertLessEqual(calibrated_similarity(.99, listing, pin), .50)

    def test_reused_reference_photo_is_a_warning_not_a_perfect_match(self):
        listing = {"title": "Brown trench coat"}
        pin = {"src": "coat.jpg", "board": "On-Top"}
        matches = rank_pin_matches([.99], [pin], listing=listing, exact_indices={0})
        self.assertLessEqual(matches[0]["sim"], .60)
        self.assertTrue(matches[0]["image_reuse_warning"])
        self.assertFalse(matches[0]["exact"])

    def test_unknown_type_is_conservative(self):
        listing = {"title": "Beautiful vintage find"}
        pin = {"src": "misc.jpg", "board": "On-Top"}
        self.assertLessEqual(calibrated_similarity(.99, listing, pin), .50)


if __name__ == "__main__":
    unittest.main()
