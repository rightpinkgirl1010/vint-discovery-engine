import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from matching import calibrated_similarity, item_type, rank_pin_matches


PINS = [
    {"src": "Pins/bags-baby/a.jpg", "url": "", "board": "bags-baby"},
    {"src": "Pins/Twinkle Toes/b.jpg", "url": "", "board": "Twinkle Toes"},
    {"src": "Pins/On-Top/c.jpg", "url": "", "board": "On-Top"},
]


class MatchingTests(unittest.TestCase):
    def test_legacy_sort_threshold_and_limit_without_listing_context(self):
        matches = rank_pin_matches([0.81, 0.95, 0.90], PINS)
        self.assertEqual([m["board"] for m in matches],
                         ["Twinkle Toes", "On-Top", "bags-baby"])
        self.assertEqual(len(rank_pin_matches([0.74, 0.739, 0.9], PINS)), 2)
        self.assertEqual(len(rank_pin_matches([.99, .98, .97], PINS, limit=2)), 2)
        self.assertEqual(rank_pin_matches([.5, .4, .3], PINS), [])

    def test_specific_item_types_are_detected(self):
        self.assertEqual(item_type({"title": "Vintage brown leather shoulder bag"}), "handbag")
        self.assertEqual(item_type({"title": "Oversized brown leather trench coat"}), "coat")
        self.assertEqual(item_type({"title": "Chunky black leather loafers"}), "shoe")

    def test_same_type_high_similarity_is_calibrated_to_90_95(self):
        listing = {"title": "Vintage brown leather trench coat"}
        pin = {"src": "coat.jpg", "board": "On-Top", "name": "Brown trench coat"}
        score = calibrated_similarity(.92, listing, pin)
        self.assertGreaterEqual(score, .90)
        self.assertLessEqual(score, .95)

    def test_cross_type_similarity_never_exceeds_50_percent(self):
        listing = {"title": "Vintage brown leather shoulder bag"}
        pin = {"src": "pants.jpg", "board": "On-Top", "name": "Brown wide-leg pants"}
        self.assertLessEqual(calibrated_similarity(.99, listing, pin), .50)

    def test_exact_reference_image_scores_100_percent(self):
        listing = {"title": "Brown trench coat"}
        pin = {"src": "coat.jpg", "board": "On-Top"}
        matches = rank_pin_matches([.60], [pin], listing=listing, exact_indices={0})
        self.assertEqual(matches[0]["sim"], 1.0)
        self.assertTrue(matches[0]["exact"])


if __name__ == "__main__":
    unittest.main()
