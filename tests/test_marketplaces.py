"""Offline tests for marketplace normalization and opt-in collection."""
import os
import pathlib
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import marketplaces


class MarketplaceTests(unittest.TestCase):
    def test_disabled_by_default_and_preserves_previous(self):
        previous = [{"id": "m|old", "platform": "Poshmark", "title": "Old bag", "url": "https://poshmark.com/listing/old"}]
        with mock.patch.dict(os.environ, {}, clear=True), \
             mock.patch.object(marketplaces, "apify_search") as apify, \
             mock.patch.object(marketplaces, "facebook_search") as facebook:
            rows, statuses = marketplaces.collect_marketplaces(previous, "now")
        self.assertEqual(rows, previous)
        self.assertTrue(all(s["status"] == "off" for s in statuses))
        apify.assert_not_called()
        facebook.assert_not_called()

    def test_normalizes_usd_listing_and_stable_id(self):
        record = {"platform": "Mercari", "title": "Vintage bag", "price": "$1,045.50",
                  "currency": "USD", "url": "https://www.mercari.com/us/item/123",
                  "image": "https://img.example/bag.jpg"}
        one = marketplaces._listing(record, "now")
        two = marketplaces._listing(record, "later")
        self.assertEqual(one["price"], 1045.5)
        self.assertEqual(one["id"], two["id"])
        self.assertEqual(one["platform"], "Mercari")
        self.assertIsNone(one["ship"])

    def test_replaces_old_platform_only_when_new_rows_exist(self):
        previous = [
            {"id": "m|old-p", "platform": "Poshmark", "title": "Old Poshmark item", "url": "https://poshmark.com/old"},
            {"id": "m|old-f", "platform": "Facebook", "title": "Old Facebook item", "url": "https://facebook.com/old"},
        ]
        record = {"platform": "Poshmark", "title": "New bag", "price": "12",
                  "currency": "USD", "url": "https://poshmark.com/new"}
        with mock.patch.dict(os.environ, {"ENABLE_APIFY_COLLECTION": "true",
                                         "ENABLE_FACEBOOK_COLLECTION": "false",
                                         "APIFY_TOKEN": "test"}, clear=True), \
             mock.patch.object(marketplaces, "apify_search", return_value=([record], [])):
            rows, _ = marketplaces.collect_marketplaces(previous, "now")
        self.assertEqual([x["id"] for x in rows if x["platform"] == "Poshmark"],
                         [marketplaces._listing(record, "now")["id"]])
        self.assertTrue(any(x["id"] == "m|old-f" for x in rows))

    def test_default_searches_are_sized_for_large_collection(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            queries = marketplaces._queries()
        self.assertEqual(len(queries), 10)
        self.assertIn("FUBU", queries[0])
        self.assertIn("Coach", queries[4])

    def test_search_limit_can_be_reduced_and_is_capped(self):
        with mock.patch.dict(os.environ, {"RESALE_QUERY_LIMIT": "4"}, clear=True):
            self.assertEqual(len(marketplaces._queries()), 4)
        with mock.patch.dict(os.environ, {"RESALE_QUERY_LIMIT": "99"}, clear=True):
            self.assertEqual(len(marketplaces._queries()), 10)

    def test_invalid_price_is_missing(self):
        self.assertIsNone(marketplaces._price("Price not available"))


if __name__ == "__main__":
    unittest.main()
