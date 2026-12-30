import unittest

from matching import rank_pin_matches


class SharedFeedbackRankingTests(unittest.TestCase):
    def setUp(self):
        self.listing = {
            "id": "listing-123",
            "title": "Red linen wide leg pants",
            "description": "Vintage red linen wide leg pants",
        }
        self.pins = [
            {"src": "pin-a", "title": "Red linen wide leg pants"},
            {"src": "pin-b", "title": "Red linen wide leg pants"},
        ]

    def test_wrong_dimensions_demote_only_the_marked_reference(self):
        baseline = rank_pin_matches(
            [0.82, 0.82], self.pins, listing=self.listing, limit=2
        )
        adjusted = rank_pin_matches(
            [0.82, 0.82], self.pins, listing=self.listing, limit=2,
            feedback={"dimensions": {
                "listing-123||pin-a": {"wrong": ["color", "material", "silhouette"]}
            }},
        )
        self.assertEqual(baseline[0]["src"], "pin-a")
        self.assertEqual(adjusted[0]["src"], "pin-b")
        self.assertLess(
            next(x["sim"] for x in adjusted if x["src"] == "pin-a"),
            next(x["sim"] for x in baseline if x["src"] == "pin-a"),
        )

    def test_not_interested_lowers_listing_match_scores(self):
        baseline = rank_pin_matches([0.82], self.pins[:1], listing=self.listing)
        adjusted = rank_pin_matches(
            [0.82], self.pins[:1], listing=self.listing,
            feedback={"overall": {"listing-123": {"label": "Not interested"}}},
        )
        self.assertLess(adjusted[0]["sim"], baseline[0]["sim"])
        self.assertEqual(adjusted[0]["score_breakdown"]["visitor_feedback_adjustment"], -0.24)

    def test_positive_feedback_is_a_small_boost(self):
        baseline = rank_pin_matches([0.82], self.pins[:1], listing=self.listing)
        adjusted = rank_pin_matches(
            [0.82], self.pins[:1], listing=self.listing,
            feedback={"overall": {"listing-123": {"label": "Strong match"}}},
        )
        self.assertGreater(adjusted[0]["sim"], baseline[0]["sim"])
        self.assertLessEqual(adjusted[0]["sim"] - baseline[0]["sim"], 0.04)

    def test_no_feedback_preserves_existing_score(self):
        baseline = rank_pin_matches([0.82], self.pins[:1], listing=self.listing)
        unchanged = rank_pin_matches([0.82], self.pins[:1], listing=self.listing, feedback={})
        self.assertEqual(unchanged[0]["sim"], baseline[0]["sim"])


if __name__ == "__main__":
    unittest.main()
