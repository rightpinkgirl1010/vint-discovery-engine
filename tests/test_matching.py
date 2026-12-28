import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from matching import calibrated_similarity, item_type, rank_pin_matches


class MatchingTests(unittest.TestCase):
    def test_pinterest_section_names_are_never_item_categories(self):
        self.assertEqual(item_type({"title": "Vintage look", "section": "On Top"}), "unknown")
        self.assertEqual(item_type({"title": "Vintage look", "board": "Bottom Bitches"}), "unknown")
        self.assertEqual(item_type({"title": "Vintage look", "section": "Bags Baby"}), "unknown")
        self.assertEqual(item_type({"title": "Vintage look", "section": "Twinkle Toes"}), "unknown")

    def test_shirt_dress_is_a_dress_not_a_shirt(self):
        listing = {"title": "Vintage 1970s Handmade Red, Blue, Tan Stripe Knit Shirt Dress"}
        self.assertEqual(item_type(listing), "dress")
        self.assertEqual(item_type({"title": "Vintage long wool coat"}), "outerwear")
        self.assertEqual(calibrated_similarity(.99, listing, {"title": "Vintage long wool coat"}), 0.0)

    def test_outerwear_variants_share_category_family(self):
        self.assertEqual(item_type({"title": "Vintage wool trench coat"}), "outerwear")
        self.assertEqual(item_type({"title": "Vintage oversized leather jacket"}), "outerwear")
        self.assertEqual(item_type({"title": "Vintage longline cardigan"}), "outerwear")

    def test_specific_non_clothing_types(self):
        self.assertEqual(item_type({"title": "Leather shoulder bag"}), "handbag")
        self.assertEqual(item_type({"title": "Chunky leather loafers"}), "shoe")
        self.assertEqual(item_type({"title": "Gold pendant necklace"}), "jewelry")

    def test_high_clip_score_alone_cannot_create_a_high_match(self):
        listing = {"title": "Vintage shoulder bag"}
        pin = {"title": "Vintage shoulder bag"}
        score = calibrated_similarity(.99, listing, pin)
        # Category + broad CLIP resemblance are not enough without distinct visual overlap.
        self.assertLess(score, .50)

    def test_image_predicted_category_can_classify_untitled_pins(self):
        self.assertEqual(item_type({"title": "", "visual_attributes": {"category": ["outerwear"]}}), "outerwear")

    def test_image_predicted_attributes_are_used_as_evidence(self):
        listing = {"title": "Vintage coat", "visual_attributes": {
            "color": ["red", "blue"], "material": ["knit"], "silhouette": ["oversized"],
            "style": ["70s"]
        }}
        pin = {"title": "Vintage coat", "visual_attributes": {
            "color": ["red", "blue"], "material": ["knit"], "silhouette": ["oversized"],
            "style": ["70s"]
        }}
        result = rank_pin_matches([.80], [{"src": "visual", **pin}], listing=listing)[0]
        self.assertEqual(result["match_evidence"]["color"], "match")
        self.assertEqual(result["match_evidence"]["material"], "match")
        self.assertEqual(result["match_evidence"]["silhouette"], "match")
        self.assertEqual(result["match_evidence"]["style"], "match")

    def test_color_material_pattern_overlap_improves_score(self):
        listing = {"title": "Vintage red blue tan striped knit shirt dress"}
        pin = {"title": "Red and blue striped knitted midi dress"}
        score = calibrated_similarity(.85, listing, pin)
        self.assertGreaterEqual(score, .65)

    def test_color_conflict_is_not_reported_as_a_match(self):
        listing = {"title": "Red leather shoulder bag"}
        pin = {"title": "Blue leather shoulder bag"}
        result = rank_pin_matches([.95], [{"src": "blue", **pin}], listing=listing)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["match_evidence"]["color"], "conflict")
        self.assertLess(result[0]["sim"], .70)

    def test_material_and_silhouette_are_reported_separately(self):
        listing = {"title": "Oversized brown wool long coat"}
        pin = {"title": "Oversized brown wool trench coat"}
        result = rank_pin_matches([.85], [{"src": "coat", **pin}], listing=listing)
        self.assertEqual(result[0]["match_evidence"]["material"], "match")
        self.assertEqual(result[0]["match_evidence"]["silhouette"], "match")
        self.assertEqual(result[0]["match_evidence"]["color"], "match")

    def test_image_category_conflict_overrules_matching_listing_titles(self):
        listing = {"title": "Vintage red dress", "visual_attributes": {"category": ["dress"]}}
        pin = {"title": "Vintage red dress", "visual_attributes": {"category": ["outerwear"]}}
        self.assertEqual(rank_pin_matches([.99], [{"src": "wrong-image", **pin}], listing=listing), [])
        self.assertEqual(calibrated_similarity(.99, listing, pin), 0.0)

    def test_cross_category_match_is_suppressed(self):
        listing = {"title": "Brown leather shoulder bag"}
        pin = {"title": "Brown leather wide leg pants", "section": "Bottom Bitches"}
        self.assertEqual(rank_pin_matches([.99], [{"src": "pants", **pin}], listing=listing), [])
        self.assertEqual(calibrated_similarity(.99, listing, pin), 0.0)

    def test_brand_conflict_is_secondary_not_identity(self):
        listing = {"title": "Michael Kors Jet Set shoulder bag", "brand": "Michael Kors"}
        pin = {"title": "Coach Jet Set shoulder bag", "brand": "Coach"}
        result = rank_pin_matches([.99], [{"src": "coach", **pin}], listing=listing)
        self.assertEqual(result[0]["match_evidence"]["brand"], "conflict")
        self.assertFalse(result[0]["same_model_evidence"])

    def test_matching_brand_and_model_is_reported_but_not_overweighted(self):
        listing = {"title": "Coach Soho shoulder bag", "brand": "Coach", "model": "Soho"}
        pin = {"title": "Coach Soho shoulder bag", "brand": "Coach", "model": "Soho"}
        result = rank_pin_matches([.91], [{"src": "soho", **pin}], listing=listing)
        self.assertTrue(result[0]["same_model_evidence"])
        self.assertIn("same model", result[0]["match_reason"].lower())
        self.assertLessEqual(result[0]["sim"], .95)

    def test_ranker_explains_each_visual_dimension(self):
        listing = {"title": "Vintage red cotton floral midi dress"}
        pins = [
            {"src": "coat", "title": "Red cotton floral coat"},
            {"src": "dress", "title": "Red cotton floral midi dress"},
        ]
        result = rank_pin_matches([.99, .80], pins, listing=listing)
        self.assertEqual([x["src"] for x in result], ["dress"])
        self.assertEqual(result[0]["match_evidence"]["category"], "match")
        self.assertEqual(result[0]["match_evidence"]["color"], "match")
        self.assertEqual(result[0]["match_evidence"]["material"], "match")
        self.assertEqual(result[0]["match_evidence"]["pattern"], "match")

    def test_exact_photo_is_a_warning_not_a_match(self):
        result = rank_pin_matches([.99], [{"src": "same", "title": "Brown leather bag"}],
                                  listing={"title": "Brown leather bag"}, exact_indices={0})
        self.assertLessEqual(result[0]["sim"], .20)
        self.assertTrue(result[0]["image_reuse_warning"])


if __name__ == "__main__":
    unittest.main()
