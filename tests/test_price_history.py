import datetime as dt
import unittest
from decimal import Decimal

from price_history import build_price_history, parse_price


UTC = dt.timezone.utc


class PriceHistoryTests(unittest.TestCase):
    def test_parse_price_handles_usd_strings_and_rejects_invalid_values(self):
        self.assertEqual(parse_price("$1,299.95"), Decimal("1299.95"))
        self.assertEqual(parse_price("155.00"), Decimal("155.00"))
        self.assertEqual(parse_price(None), None)
        self.assertEqual(parse_price("Make an offer"), None)
        self.assertEqual(parse_price("$20-$30"), None)
        self.assertEqual(parse_price("$20 was $35"), None)
        self.assertEqual(parse_price(-5), None)

    def test_first_observation_establishes_history_without_fake_drop(self):
        now = dt.datetime(2026, 12, 31, 12, tzinfo=UTC)
        listings = [{
            "id": "item-1", "title": "Vintage Coach bag", "price": "100.00",
            "price_currency": "USD", "url": "https://example.test/item-1",
            "platform": "Seller", "image": "https://example.test/image.jpg",
        }]
        history, drops = build_price_history(listings, now=now)
        record = history["listings"]["item-1"]
        self.assertEqual(record["current_price"], "100.00")
        self.assertEqual(len(record["history"]), 1)
        self.assertEqual(drops["drops"], [])

    def test_price_decrease_creates_a_single_drop_event(self):
        now = dt.datetime(2026, 12, 31, 12, tzinfo=UTC)
        initial, initial_drops = build_price_history([{
            "id": "item-1", "title": "Vintage Coach bag", "price": "100.00", "price_currency": "USD"
        }], now=now)
        later, drops = build_price_history([{
            "id": "item-1", "title": "Vintage Coach bag", "price": "80.00", "price_currency": "USD"
        }], initial, initial_drops, now + dt.timedelta(hours=1))
        self.assertEqual(len(later["listings"]["item-1"]["history"]), 2)
        self.assertEqual(len(drops["drops"]), 1)
        self.assertEqual(drops["drops"][0]["drop_amount"], "20.00")
        self.assertEqual(drops["drops"][0]["drop_percent"], 20.0)

        unchanged, still_drops = build_price_history([{
            "id": "item-1", "title": "Vintage Coach bag", "price": "80.00", "price_currency": "USD"
        }], later, drops, now + dt.timedelta(hours=2))
        self.assertEqual(len(unchanged["listings"]["item-1"]["history"]), 2)
        self.assertEqual(len(still_drops["drops"]), 1)

    def test_unchanged_prices_get_at_most_one_daily_snapshot(self):
        now = dt.datetime(2026, 12, 31, 12, tzinfo=UTC)
        first, drops = build_price_history([{
            "id": "item-2", "title": "Vintage jacket", "price": "75", "price_currency": "USD"
        }], now=now)
        same_day, drops = build_price_history([{
            "id": "item-2", "title": "Vintage jacket", "price": "75.00", "price_currency": "USD"
        }], first, drops, now + dt.timedelta(hours=4))
        next_day, drops = build_price_history([{
            "id": "item-2", "title": "Vintage jacket", "price": "75.00", "price_currency": "USD"
        }], same_day, drops, now + dt.timedelta(days=1, minutes=1))
        self.assertEqual(len(same_day["listings"]["item-2"]["history"]), 1)
        self.assertEqual(len(next_day["listings"]["item-2"]["history"]), 2)

    def test_excluded_and_non_usd_listings_are_not_tracked(self):
        now = dt.datetime(2026, 12, 31, 12, tzinfo=UTC)
        listings = [
            {"id": "bad-1", "title": "Sean John jacket", "price": "20", "price_currency": "USD"},
            {"id": "bad-2", "title": "Mystery bag bundle", "price": "20", "price_currency": "USD"},
            {"id": "bad-3", "title": "Vintage coat", "price": "20", "price_currency": "EUR"},
            {"id": "bad-4", "title": "Vintage coat", "price": "20", "price_currency": "USD", "active": False},
        ]
        history, drops = build_price_history(listings, now=now)
        self.assertEqual(history["listings"], {})
        self.assertEqual(drops["drops"], [])


if __name__ == "__main__":
    unittest.main()
