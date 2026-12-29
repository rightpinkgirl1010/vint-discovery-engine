import datetime
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from shop_all import (
    MIN_PINTEREST_MATCH,
    TARGET_MATCHED,
    annotate,
    is_active,
    next_search_page,
    progress,
    pin_image_key,
    pinterest_match_progress,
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


    def test_preliminary_archetype_affinity_never_counts_as_a_qualified_pinterest_match(self):
        row = self.listing(
            sim=0,
            visual_similarity=0,
            pinMatches=[],
            pinArchetypeMatches=[{
                "section": "On Top",
                "descriptor": "a vintage black lace shirt",
                "affinity": 0.91,
                "stage": "preliminary",
            }],
        )
        state = progress([row], self.now)
        self.assertEqual(state["pinterest_matched_active"], 0)
        self.assertEqual(state["search_parameter_fallbacks"], 1)
        self.assertEqual(state["listings"][0]["shop_all_match_tier"], "search")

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

    def test_pinterest_matching_progress_tracks_every_photo_against_one_reference_set(self):
        from shop_all import pin_image_key
        reference_key = "pinset-123"
        rows = [
            {"id": "done", "image": "https://img.example/done.jpg",
             "pinKey": reference_key,
             "pinMatchImageKey": pin_image_key("https://img.example/done.jpg"),
             "pinMatches": []},
            {"id": "pending", "image": "https://img.example/pending.jpg"},
            {"id": "stale", "image": "https://img.example/stale.jpg",
             "pinKey": "old-pinset",
             "pinMatchImageKey": pin_image_key("https://img.example/stale.jpg")},
            {"id": "no-photo", "title": "No source photo"},
        ]
        state = pinterest_match_progress(rows, reference_key, 120, 240, 1, "now")
        self.assertEqual(state["status"], "pending")
        self.assertEqual(state["photo_listings"], 3)
        self.assertEqual(state["processed"], 1)
        self.assertEqual(state["pending"], 2)
        self.assertEqual(state["processed_this_run"], 1)
        self.assertEqual(state["reference_count"], 120)

    def test_pinterest_matching_requires_current_image_fingerprint(self):
        key = "pinset-123"
        row = {"image": "https://img.example/new.jpg", "pinKey": key,
               "pinMatchImageKey": pin_image_key("https://img.example/old.jpg")}
        state = pinterest_match_progress([row], key, 100, 240)
        self.assertEqual(state["processed"], 0)
        self.assertEqual(state["pending"], 1)

    def test_pinterest_matching_waits_when_reference_pins_are_unavailable(self):
        state = pinterest_match_progress([{"image": "https://img.example/a.jpg"}], None, 0, 240)
        self.assertEqual(state["status"], "waiting_for_pins")
        self.assertEqual(state["processed"], 0)
        self.assertEqual(state["pending"], 1)

    def test_pinterest_matching_reports_complete_only_when_all_photos_are_done(self):
        url = "https://img.example/a.jpg"
        state = pinterest_match_progress([{"image": url, "pinKey": "stable",
                                           "pinMatchImageKey": pin_image_key(url)}],
                                         "stable", 50, 240)
        self.assertEqual(state["status"], "complete")
        self.assertEqual(state["processed"], 1)
        self.assertEqual(state["pending"], 0)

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
