import datetime
import unittest

from shop_all import (
    MIN_PINTEREST_MATCH,
    TARGET_MATCHED,
    annotate,
    is_active,
    next_search_page,
    progress,
)


class ShopAllTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime.datetime(2026, 12, 28, 12, 0, tzinfo=datetime.timezone.utc)

    def listing(self, **extra):
        row = {
            "id": "item-1",
            "title": "Vintage leather shoulder bag",
            "url": "https://example.com/item-1",
            "checked": self.now.isoformat(),
            "active": True,
            "search_fit": True,
            "sim": 0.62,
            "pinMatches": [{"sim": 0.62, "image_reuse_warning": False, "qualified_visual_match": True}],
        }
        row.update(extra)
        return row

    def test_active_listing_with_50_percent_match_counts_toward_target(self):
        state = progress([self.listing()], self.now)
        self.assertEqual(state["pinterest_matched_active"], 1)
        self.assertEqual(state["target"], TARGET_MATCHED)
        self.assertEqual(state["minimum_pinterest_match"], MIN_PINTEREST_MATCH)
        self.assertFalse(state["target_met"])

    def test_search_parameter_match_is_retained_but_not_counted_as_pinterest_match(self):
        state = progress([self.listing(sim=0.42, pinMatches=[{"sim": 0.42}])], self.now)
        self.assertEqual(state["pinterest_matched_active"], 0)
        self.assertEqual(state["search_parameter_fallbacks"], 1)
        self.assertEqual(state["listings"][0]["shop_all_match_tier"], "search")

    def test_stale_or_unverified_cached_listing_does_not_count_as_active(self):
        old = self.now - datetime.timedelta(hours=48)
        state = progress([self.listing(checked=old.isoformat())], self.now)
        self.assertEqual(state["active_listings"], 0)
        self.assertEqual(state["pinterest_matched_active"], 0)
        self.assertEqual(state["listings"][0]["shop_all_match_tier"], "unverified")

    def test_unqualified_high_score_cannot_inflate_qualified_match_score(self):
        row = self.listing(
            sim=0.98,
            visual_similarity=0.98,
            pinMatches=[
                {"sim": 0.98, "qualified_visual_match": False},
                {"sim": 0.54, "qualified_visual_match": True},
            ],
        )
        state = progress([row], self.now)
        self.assertEqual(state["pinterest_matched_active"], 1)
        self.assertEqual(state["listings"][0]["visual_similarity"], 0.54)

    def test_unsubstantiated_image_similarity_does_not_count_as_pinterest_match(self):
        state = progress([self.listing(pinMatches=[{"sim": 0.62, "qualified_visual_match": False}])], self.now)
        self.assertEqual(state["pinterest_matched_active"], 0)
        self.assertEqual(state["search_parameter_fallbacks"], 1)

    def test_reused_photo_does_not_count_as_genuine_pinterest_match(self):
        state = progress([self.listing(pinMatches=[{
            "sim": 0.62, "image_reuse_warning": True, "qualified_visual_match": True
        }])], self.now)
        self.assertEqual(state["pinterest_matched_active"], 0)


    def test_photo_matching_budget_is_balanced_across_feeds(self):
        from shop_all import balanced_match_batch
        rows = [
            {"id": "a1", "source": "eBay"},
            {"id": "a2", "source": "eBay"},
            {"id": "a3", "source": "eBay"},
            {"id": "b1", "source": "Depop"},
            {"id": "b2", "source": "Depop"},
            {"id": "c1", "source": "Vintage shop"},
        ]
        selected = balanced_match_batch(rows, 3)
        self.assertEqual({row["source"] for row in selected}, {"eBay", "Depop", "Vintage shop"})
        self.assertEqual(len(selected), 3)

    def test_deeper_search_page_advances_until_target_met(self):
        self.assertEqual(next_search_page(1, 80), 2)
        self.assertEqual(next_search_page(9, 80), 10)
        self.assertEqual(next_search_page(35, 80), 1)
        self.assertEqual(next_search_page(4, TARGET_MATCHED), 5)

    def test_missing_checked_timestamp_only_counts_explicitly_active_listing(self):
        self.assertTrue(is_active({"active": True}, self.now))
        self.assertFalse(is_active({"active": False, "checked": self.now.isoformat()}, self.now))


if __name__ == "__main__":
    unittest.main()
