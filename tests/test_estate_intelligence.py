import unittest

from estate_intelligence import build_intelligence, score_sale


class EstateIntelligenceTests(unittest.TestCase):
    def test_scores_relevant_vintage_sale_with_explanations(self):
        row = {
            "id": "sale-1", "title": "Estate sale closet cleanout",
            "description": "Old purses, vintage clothing, leather handbags, shoes and costume jewelry. Boxes of assorted accessories. Negotiable.",
            "photos": ["one.jpg", "two.jpg", "three.jpg"],
            "event_date": "2027-01-10", "city": "Frederick", "state": "MD",
            "url": "https://example.com/sale-1",
        }
        result = score_sale(row)
        self.assertGreaterEqual(result["score"], 65)
        self.assertIn("handbags", result["categories"])
        self.assertIn("shoes", result["categories"])
        self.assertTrue(any(x["type"] == "discovery" for x in result["evidence"]))
        self.assertEqual(result["photo_count"], 3)

    def test_no_unverified_visual_claims(self):
        result = score_sale({"title": "Vintage estate sale", "description": "Handbags and clothing"})
        self.assertEqual(result["photo_count"], 0)
        self.assertFalse(any("photo" in x["label"].lower() for x in result["evidence"]))
        self.assertIn("not automatically verified", result["caveat"])

    def test_penalizes_irrelevant_vehicle_sale(self):
        result = score_sale({"title": "Estate auction: tractor and vehicle only"})
        self.assertLess(result["score"], 20)
        self.assertTrue(any(x["type"] == "caution" for x in result["evidence"]))

    def test_deduplicates_and_preserves_withheld_address(self):
        rows = [
            {"id": "a", "title": "Estate sale with vintage purses", "city": "Frederick", "address_withheld": True},
            {"id": "a", "description": "Closet cleanout and assorted bags", "url": "https://example.com/a"},
        ]
        result = build_intelligence(rows, updated="2026-12-30T00:00:00Z")
        self.assertEqual(result["count"], 1)
        self.assertTrue(result["events"][0]["address_withheld"])
        self.assertIsNone(result["events"][0]["address"])

    def test_empty_and_non_sale_rows_are_safe(self):
        self.assertEqual(build_intelligence([])["count"], 0)
        self.assertEqual(score_sale({})["score"], 0)


if __name__ == "__main__":
    unittest.main()
