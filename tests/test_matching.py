import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from matching import calibrated_similarity, item_type, rank_pin_matches


class MatchingTests(unittest.TestCase):
    def test_board_sections_identify_categories(self):
        self.assertEqual(item_type({"title": "Vintage look", "section": "Bags Baby"}), "handbag")
        self.assertEqual(item_type({"title": "Vintage look", "section": "Twinkle Toes"}), "shoe")
        self.assertEqual(item_type({"title": "Vintage look", "section": "On Top"}), "shirt")
        self.assertEqual(item_type({"title": "Vintage look", "section": "Bottom Bitches"}), "pants")

    def test_specific_item_types(self):
        self.assertEqual(item_type({"title": "Leather shoulder bag"}), "handbag")
        self.assertEqual(item_type({"title": "Oversized leather trench coat"}), "coat")
        self.assertEqual(item_type({"title": "Chunky leather loafers"}), "shoe")

    def test_model_and_brand_evidence_gets_high_confidence(self):
        listing = {"title": "Coach Soho shoulder bag", "brand": "Coach", "model": "Soho"}
        pin = {"title": "Coach Soho shoulder bag", "brand": "Coach", "model": "Soho"}
        self.assertGreaterEqual(calibrated_similarity(.91, listing, pin), .90)

    def test_different_brands_cannot_be_same_model(self):
        listing = {"title": "Michael Kors Jet Set shoulder bag", "brand": "Michael Kors"}
        pin = {"title": "Coach Jet Set shoulder bag", "brand": "Coach"}
        self.assertLess(calibrated_similarity(.99, listing, pin), .90)

    def test_cross_category_match_is_suppressed(self):
        listing = {"title": "Brown leather shoulder bag"}
        pin = {"title": "Brown leather wide leg pants", "section": "Bottom Bitches"}
        self.assertLessEqual(calibrated_similarity(.99, listing, pin), .25)

    def test_generic_same_category_is_not_identity(self):
        listing = {"title": "Vintage brown leather shoulder bag", "brand": "Coach"}
        pin = {"title": "Brown leather hobo bag", "brand": "Dooney"}
        self.assertLess(calibrated_similarity(.99, listing, pin), .90)

    def test_missing_brand_and_model_stays_below_identity_threshold(self):
        listing = {"title": "Vintage Jet Set shoulder bag"}
        pin = {"title": "Jet Set shoulder bag"}
        self.assertLess(calibrated_similarity(.99, listing, pin), .90)

    def test_color_material_are_supporting_not_identity(self):
        listing = {"title": "Brown leather shoulder bag", "brand": "Coach", "color": "brown", "material": "leather"}
        pin = {"title": "Brown leather shoulder bag", "brand": "Coach", "color": "brown", "material": "leather"}
        self.assertLess(calibrated_similarity(.88, listing, pin), .90)

    def test_ranked_by_calibrated_score_and_explains_reason(self):
        listing = {"title": "Coach Soho shoulder bag", "brand": "Coach", "model": "Soho"}
        pins = [
            {"src": "a", "title": "Brown leather bag", "brand": "Dooney"},
            {"src": "b", "title": "Coach Soho shoulder bag", "brand": "Coach", "model": "Soho"},
        ]
        result = rank_pin_matches([.99, .86], pins, listing=listing)
        self.assertEqual(result[0]["src"], "b")
        self.assertIn("Brand/model", result[0]["match_reason"])

    def test_ranker_hides_cross_category_reference_cards(self):
        listing = {"title": "Brown leather shoulder bag"}
        pins = [{"src": "pants", "title": "Brown wide leg pants", "section": "Bottom Bitches"}]
        self.assertEqual(rank_pin_matches([.99], pins, listing=listing), [])

    def test_exact_photo_is_warning_not_proof(self):
        result = rank_pin_matches([.99], [{"src": "same", "title": "Brown bag"}],
                                  listing={"title": "Brown bag"}, exact_indices={0})
        self.assertLessEqual(result[0]["sim"], .60)
        self.assertTrue(result[0]["image_reuse_warning"])


if __name__ == "__main__":
    unittest.main()
