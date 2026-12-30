import pathlib
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import etsy_api
from etsy_connector import ConnectorResult


class FakeEtsyConnector:
    configured = True

    def __init__(self, listings=None, status="ok", error=None):
        self.listings = listings or []
        self.status = status
        self.error = error
        self.calls = []

    def search_active_listings(self, **kwargs):
        self.calls.append(kwargs)
        return ConnectorResult(status=self.status, listings=self.listings, count=len(self.listings),
                               source="Etsy Open API v3", configured=True, error=self.error)


class EtsyMarketplaceCollectorTests(unittest.TestCase):
    def test_disabled_collector_makes_no_api_calls(self):
        connector = mock.Mock()
        rows, status = etsy_api.collect({"enabled": False}, [], "2026-01-01T00:00:00Z", connector)
        self.assertEqual((rows, status["status"]), ([], "off"))
        connector.search_active_listings.assert_not_called()

    def test_missing_key_is_reported_without_search(self):
        connector = mock.Mock(configured=False)
        rows, status = etsy_api.collect({"enabled": True, "queries": ["coach"]}, [], "2026-01-01T00:00:00Z", connector)
        self.assertEqual((rows, status["status"]), ([], "not_configured"))
        connector.search_active_listings.assert_not_called()

    def test_official_api_rows_are_normalized_and_search_is_bounded(self):
        connector = FakeEtsyConnector([{
            "title": "Vintage Coach leather bag", "url": "https://www.etsy.com/listing/7/coach",
            "price": "25.00", "currency": "USD", "image_url": "https://i.etsystatic.com/a.jpg",
            "shop_name": "ExampleShop", "tags": ["vintage"],
        }])
        rows, status = etsy_api.collect(
            {"enabled": True, "queries": ["coach", "vintage bag"], "max_searches_per_run": 1,
             "max_price": 100, "shop_location": "United States"},
            [], "2026-01-01T00:00:00Z", connector,
        )
        self.assertEqual((status["status"], len(rows)), ("ok", 1))
        self.assertTrue(rows[0]["api_verified"])
        self.assertEqual(rows[0]["source"], "Etsy")
        self.assertEqual(connector.calls[0]["max_price"], 100)
        self.assertEqual(connector.calls[0]["shop_location"], "United States")
        self.assertEqual(len(connector.calls), 1)

    def test_api_failure_preserves_previous_etsy_rows(self):
        old = {"id": "etsy|old", "source": "Etsy", "title": "Old bag",
               "url": "https://www.etsy.com/listing/1/old", "price": "20", "active": True}
        connector = FakeEtsyConnector(status="blocked", error="http_403")
        rows, status = etsy_api.collect(
            {"enabled": True, "queries": ["coach"]}, [old], "2026-01-01T00:00:00Z", connector
        )
        self.assertEqual(status["status"], "blocked")
        self.assertEqual(rows[0]["id"], "etsy|old")
        self.assertFalse(rows[0]["active"])


if __name__ == "__main__":
    unittest.main()
