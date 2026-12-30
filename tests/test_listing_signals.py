"""Unit tests for listing_signals.analyze_listing_signals."""

import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from listing_signals import analyze_listing_signals


class TestListingSignals(unittest.TestCase):
    def test_bulk_lot_with_explicit_count_and_price_per_item(self):
        result = analyze_listing_signals(
            {
                "title": "Lot of 10 vintage workwear jackets",
                "description": "Selling together as a single bulk haul.",
                "price": 150,
            }
        )
        self.assertTrue(result["is_bulk_lot"])
        self.assertEqual(result["estimated_item_count"], 10)
        self.assertEqual(result["price_per_item"], 15.0)
        self.assertEqual(result["score_breakdown"]["bulk_lot"], 25)
        self.assertEqual(result["score_breakdown"]["price_per_item"], 15)
        self.assertEqual(result["deal_confidence"], "signals_only_not_market_value")
        self.assertEqual(result["fit_score"], 15)

    def test_bulk_lot_keyword_without_explicit_count(self):
        result = analyze_listing_signals(
            {
                "title": "Reseller wholesale box",
                "description": "Assorted vintage tees, all must go.",
                "price": 60,
            }
        )
        self.assertTrue(result["is_bulk_lot"])
        self.assertEqual(result["estimated_item_count"], 0)
        self.assertIsNone(result["price_per_item"])
        self.assertEqual(result["score_breakdown"]["bulk_lot"], 5)
        self.assertEqual(result["score_breakdown"]["price_per_item"], 0)

    def test_single_item_not_bulk_lot(self):
        result = analyze_listing_signals(
            {
                "title": "Single denim jacket",
                "description": "Good condition, worn twice.",
                "price": 45,
            }
        )
        self.assertFalse(result["is_bulk_lot"])
        self.assertEqual(result["estimated_item_count"], 1)
        self.assertEqual(result["price_per_item"], 45.0)
        self.assertEqual(result["score_breakdown"]["bulk_lot"], 0)

    def test_negotiation_signals_all_text_categories(self):
        result = analyze_listing_signals(
            {
                "title": "Moving sale - estate cleanout bundle",
                "description": "Storage unit items, make an offer / OBO, combine shipping.",
                "price": 100,
                "age_days": 5,
            }
        )
        for signal in (
            "moving_sale",
            "estate_inherited",
            "storage_cleanout",
            "make_offer",
            "bundle",
        ):
            self.assertIn(signal, result["negotiation_signals"])
        self.assertNotIn("long_listed", result["negotiation_signals"])

    def test_estate_cleanout_matches_estate_inherited(self):
        result = analyze_listing_signals(
            {
                "title": "Estate cleanout find",
                "description": "Vintage leather boots.",
                "price": 80,
            }
        )
        self.assertIn("estate_inherited", result["negotiation_signals"])

    def test_long_listed_threshold(self):
        below = analyze_listing_signals({"title": "Vintage coat", "age_days": 29})
        exact = analyze_listing_signals({"title": "Vintage coat", "age_days": 30})
        above = analyze_listing_signals({"title": "Vintage coat", "age_days": 45})
        missing = analyze_listing_signals({"title": "Vintage coat", "age_days": None})

        self.assertNotIn("long_listed", below["negotiation_signals"])
        self.assertIn("long_listed", exact["negotiation_signals"])
        self.assertIn("long_listed", above["negotiation_signals"])
        self.assertNotIn("long_listed", missing["negotiation_signals"])

    def test_shoe_sizes_us_and_eu_explicit_labels(self):
        result = analyze_listing_signals(
            {
                "title": "Vintage sneakers US 10.5 and US 12",
                "description": "Also have US 11.5, EU 41, EU 44, EU 46. Ignore US 9 and EU 40.",
                "price": 120,
            }
        )
        self.assertEqual(
            result["shoe_sizes"],
            ["US 10.5", "US 12", "US 11.5", "EU 41", "EU 44", "EU 46"],
        )
        self.assertEqual(result["fit_score"], 15)
        self.assertEqual(result["deal_signal_score"], result["opportunity_score"])
        self.assertEqual(result["score_breakdown"], {
            "bulk_lot": 0, "price_per_item": 0, "negotiation_signals": 0
        })

    def test_shoe_sizes_require_explicit_label(self):
        result = analyze_listing_signals(
            {
                "title": "10 vintage shirts from 1945",
                "description": "Sized 11 and 42 without region label.",
                "price": 50,
            }
        )
        self.assertEqual(result["shoe_sizes"], [])
        self.assertEqual(result["fit_score"], 0)

    def test_invalid_and_none_fields(self):
        self.assertIsInstance(analyze_listing_signals(None), dict)
        self.assertIsInstance(analyze_listing_signals({}), dict)

        result = analyze_listing_signals(
            {
                "title": None,
                "description": 12345,
                "price": "not-a-price",
                "age_days": "invalid",
                "size": None,
            }
        )
        self.assertFalse(result["is_bulk_lot"])
        self.assertEqual(result["estimated_item_count"], 1)
        self.assertIsNone(result["price_per_item"])
        self.assertEqual(result["negotiation_signals"], [])
        self.assertEqual(result["shoe_sizes"], [])
        self.assertEqual(result["opportunity_score"], 0)
        self.assertEqual(sum(result["score_breakdown"].values()), 0)

    def test_score_breakdown_is_transparent_and_bounded(self):
        result = analyze_listing_signals(
            {
                "title": "Lot of 8 vintage boots US 10.5 / EU 44",
                "description": "Moving sale, estate cleanout, storage unit, make an offer, bundle deal.",
                "price": "$40.00",
                "age_days": 60,
            }
        )
        breakdown = result["score_breakdown"]
        self.assertEqual(
            set(breakdown.keys()),
            {"bulk_lot", "price_per_item", "negotiation_signals"},
        )
        self.assertEqual(result["opportunity_score"], sum(breakdown.values()))
        self.assertEqual(result["opportunity_score"], 85)
        self.assertEqual(result["deal_signal_score"], 85)
        self.assertEqual(result["fit_score"], 15)
        self.assertGreaterEqual(result["opportunity_score"], 0)
        self.assertLessEqual(result["opportunity_score"], 100)

    def test_long_listed_uses_source_timestamps_when_age_days_is_missing(self):
        result = analyze_listing_signals({
            "title": "Vintage leather jacket",
            "listed": "2026-11-29T12:00:00Z",
            "checked": "2026-12-30T12:00:00Z",
        })
        self.assertIn("long_listed", result["negotiation_signals"])

    def test_explicit_age_days_takes_precedence_over_source_timestamps(self):
        result = analyze_listing_signals({
            "title": "Vintage leather jacket",
            "age_days": 2,
            "listed": "2026-01-01T00:00:00Z",
            "checked": "2026-12-30T00:00:00Z",
        })
        self.assertNotIn("long_listed", result["negotiation_signals"])

    def test_invalid_or_future_listing_timestamps_do_not_create_negotiation_signal(self):
        invalid = analyze_listing_signals({
            "title": "Vintage leather jacket",
            "listed": "not-a-date",
            "checked": "2026-12-30T00:00:00Z",
        })
        future = analyze_listing_signals({
            "title": "Vintage leather jacket",
            "listed": "2027-01-01T00:00:00Z",
            "checked": "2026-12-30T00:00:00Z",
        })
        self.assertNotIn("long_listed", invalid["negotiation_signals"])
        self.assertNotIn("long_listed", future["negotiation_signals"])


if __name__ == "__main__":
    unittest.main()
