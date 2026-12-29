import unittest
from unittest.mock import patch

import ebay_api
import marketplace_collectors


class EbayBrowseApiTests(unittest.TestCase):
    def test_missing_credentials_reports_not_configured_and_keeps_old_rows(self):
        old = [{"id": "eBay|old", "source": "eBay", "title": "Old listing", "active": True}]
        rows, status = ebay_api.collect(
            {"enabled": True, "queries": ["vintage jacket"]},
            old,
            "2026-12-29T00:00:00Z",
            environ={},
        )
        self.assertEqual(status["status"], "not_configured")
        self.assertEqual(len(rows), 1)
        self.assertFalse(rows[0]["active"])
        self.assertEqual(rows[0]["availability_status"], "unverified")

    @patch.dict("os.environ", {"EBAY_CLIENT_ID": "test-id", "EBAY_CLIENT_SECRET": "test-secret"})
    @patch("ebay_api._json_request")
    def test_official_api_results_become_normalized_listings(self, request):
        request.side_effect = [
            {"access_token": "test-token"},
            {"itemSummaries": [{
                "itemId": "v1|123456789",
                "title": "Vintage black leather jacket",
                "itemWebUrl": "https://www.ebay.com/itm/123456789",
                "price": {"value": "45.00", "currency": "USD"},
                "image": {"imageUrl": "https://i.ebayimg.com/images/g/example/s-l1600.jpg"},
                "condition": "Used",
                "itemLocation": {"city": "Frederick", "stateOrProvince": "MD"},
            }]},
        ]
        rows, status = ebay_api.collect(
            {"enabled": True, "queries": ["vintage leather jacket"]},
            [],
            "2026-12-29T00:00:00Z",
        )
        self.assertEqual(status["status"], "ok")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["source"], "eBay")
        self.assertEqual(rows[0]["price"], "45.00")
        self.assertEqual(rows[0]["location"], "Frederick, MD")
        self.assertEqual(request.call_count, 2)
        search_call = request.call_args_list[1]
        self.assertIn("browse/v1/item_summary/search", search_call.args[0])
        self.assertTrue(search_call.args[1]["Authorization"].startswith("Bearer "))

    @patch.dict("os.environ", {"EBAY_CLIENT_ID": "test-id", "EBAY_CLIENT_SECRET": "test-secret"})
    @patch("ebay_api._token", return_value="test-token")
    @patch("ebay_api._json_request", side_effect=ebay_api.EbayApiError("eBay API HTTP 403: denied", 403))
    def test_missing_api_price_currency_is_not_assumed_to_be_usd(self):
        row = ebay_api._listing({
            "itemId": "v1|unknown-currency",
            "title": "Vintage denim jacket",
            "itemWebUrl": "https://www.ebay.com/itm/unknown-currency",
            "price": {"value": "45.00"},
        })
        self.assertIsNone(row["currency"])

    def test_api_block_keeps_prior_rows_unverified(self, request, token):
        old = [{"id": "eBay|old", "source": "eBay", "title": "Old listing", "active": True}]
        rows, status = ebay_api.collect(
            {"enabled": True, "queries": ["vintage jacket"]},
            old,
            "2026-12-29T00:00:00Z",
        )
        self.assertEqual(status["status"], "blocked")
        self.assertFalse(rows[0]["active"])
        self.assertEqual(rows[0]["availability_status"], "unverified")

    @patch("ebay_api.collect", return_value=([], {
        "name": "eBay", "status": "not_configured", "count": 0,
        "message": "Missing credentials", "checked": "now"
    }))
    def test_marketplace_collector_routes_ebay_to_official_api(self, api_collect):
        rows, statuses = marketplace_collectors.collect(
            {"ebay": {"enabled": True, "queries": ["vintage jacket"]}},
            [],
            "now",
        )
        api_collect.assert_called_once()
        self.assertNotIn("eBay", marketplace_collectors.PLATFORMS)
        self.assertEqual(rows, [])
        self.assertEqual(statuses[0]["status"], "not_configured")


if __name__ == "__main__":
    unittest.main()
