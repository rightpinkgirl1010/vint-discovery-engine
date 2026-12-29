import unittest

import dupe_matcher as dm


class TestDupeMatcher(unittest.TestCase):
    def test_normalize_and_tokenize(self):
        self.assertEqual(dm.normalize_text("Caf\u00e9 \u2014 Vintage Silk!"), "cafe vintage silk")
        tokens = dm.tokenize("Vintage Black Leather Handbag NWT")
        self.assertEqual(tokens, ["black", "leather", "handbag"])

    def test_extract_attributes(self):
        attrs = dm.extract_attributes(
            {"title": "Espresso Suede Shoulder Bag", "brand": "Coach"}
        )
        self.assertEqual(attrs["category"], "handbag")
        self.assertIn("espresso", attrs["colors"])
        self.assertIn("suede", attrs["materials"])
        self.assertEqual(attrs["brand"], "coach")

    def test_score_dupe_pair_prefers_matching_attributes(self):
        target = {
            "id": "t1",
            "title": "Vintage Burgundy Leather Shoulder Bag",
            "brand": "Coach",
            "price": 180,
            "url": "https://example.com/target",
        }
        close_dupe = {
            "id": "c1",
            "title": "Burgundy Leather Shoulder Bag",
            "brand": "No Brand",
            "price": 45,
            "url": "https://example.com/dupe",
        }
        unrelated = {
            "id": "c2",
            "title": "White Cotton Tennis Sneakers",
            "brand": "Nike",
            "price": 60,
            "url": "https://example.com/sneakers",
        }
        dupe_result = dm.score_dupe_pair(target, close_dupe)
        unrelated_result = dm.score_dupe_pair(target, unrelated)
        self.assertGreater(dupe_result["score"], unrelated_result["score"])
        self.assertEqual(dupe_result["shared_attributes"]["category"], "handbag")
        self.assertIn("burgundy", dupe_result["shared_attributes"]["colors"])
        self.assertIn("leather", dupe_result["shared_attributes"]["materials"])
        self.assertFalse(dupe_result["same_brand"])
        self.assertEqual(dupe_result["price_delta"], -135.0)
        self.assertEqual(dupe_result["price_ratio"], 0.25)

    def test_find_dupes_filters_self_and_cheaper_only(self):
        target = {
            "id": "item-1",
            "title": "Black Velvet Slip Dress",
            "price": 90,
            "url": "https://example.com/item-1",
        }
        candidates = [
            target,
            {"id": "item-2", "title": "Black Velvet Slip Dress", "price": 120, "url": "https://example.com/item-2"},
            {"id": "item-3", "title": "Black Velvet Midi Slip Dress", "price": 32, "url": "https://example.com/item-3"},
            {"id": "item-4", "title": "Brown Suede Chelsea Boot", "price": 40, "url": "https://example.com/item-4"},
        ]
        results = dm.find_dupes(target, candidates, min_score=0.3, cheaper_only=True)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["listing"]["id"], "item-3")

    def test_deduplicate_listings_keeps_richer_lower_price_entry(self):
        listings = [
            {"id": "a", "title": "Vintage Olive Linen Blazer", "price": 55, "url": "https://example.com/a"},
            {"id": "b", "title": "Vintage Olive Linen Blazer", "price": 42, "image": "https://example.com/b.jpg", "url": "https://example.com/b"},
            {"id": "c", "title": "Gold Chain Pendant Necklace", "price": 25, "url": "https://example.com/c"},
        ]
        deduped = dm.deduplicate_listings(listings, similarity_threshold=0.85)
        self.assertEqual(len(deduped), 2)
        self.assertEqual(deduped[0]["id"], "b")
        self.assertEqual(deduped[1]["id"], "c")


if __name__ == "__main__":
    unittest.main()
