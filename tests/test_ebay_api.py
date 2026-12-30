import io
import pathlib
import sys
import unittest
import urllib.error
from unittest.mock import patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import ebay_api
import marketplace_collectors


class EbayBrowseApiTests(unittest.TestCase):
    def test_missing_api_price_currency_is_not_assumed_to_be_usd(self):
        row = ebay_api._listing({
            "itemId": "v1|unknown-currency",
            "title": "Vintage denim jacket",
            "itemWebUrl": "https://www.ebay.com/itm/unknown-currency",
            "price": {"value": "45.00"},
        }, "2026-12-29T00:00:00Z", "vintage denim jacket")
        self.assertIsNone(row["currency"])
        self.assertIsNone(row["price_currency"])

    def test_priority_searches_reserve_six_hourly_slots_for_bags_and_rotate(self):
        settings = {
            "priority_queries": [f"bag query {i}" for i in range(12)],
            "queries": [f"general query {i}" for i in range(8)],
            "priority_searches_per_run": 6,
            "max_searches_per_run": 2,
            "max_total_searches_per_run": 8,
        }
        first, priority_count = ebay_api._select_queries(settings, "2026-12-30T00:00:00Z")
        second, second_priority_count = ebay_api._select_queries(settings, "2026-12-30T01:00:00Z")
        self.assertEqual(len(first), 8)
        self.assertEqual(priority_count, 6)
        self.assertEqual(second_priority_count, 6)
        self.assertTrue(all(query.startswith("bag query") for query in first[:6]))
        self.assertTrue(all(query.startswith("general query") for query in first[6:]))
        self.assertNotEqual(first[:6], second[:6])
        self.assertNotEqual(first[6:], second[6:])

    def test_empty_priority_pool_falls_back_to_the_full_configured_budget(self):
        settings = {
            "priority_queries": [],
            "queries": [f"general query {i}" for i in range(12)],
            "priority_searches_per_run": 6,
            "max_searches_per_run": 2,
            "max_total_searches_per_run": 8,
        }
        selected, priority_count = ebay_api._select_queries(settings, "2026-12-30T00:00:00Z")
        self.assertEqual(len(selected), 8)
        self.assertEqual(priority_count, 0)

    def test_legacy_query_configuration_keeps_existing_rotation(self):
        settings = {"queries": ["vintage jacket", "vintage coat"], "max_searches_per_run": 12}
        selected, priority_count = ebay_api._select_queries(settings, "2026-12-30T00:00:00Z")
        self.assertEqual(selected, ["vintage jacket", "vintage coat"])
        self.assertEqual(priority_count, 0)

    @patch.dict("os.environ", {"EBAY_CLIENT_ID": "test-id", "EBAY_CLIENT_SECRET": "test-secret"})
    @patch("ebay_api._token", return_value="test-token")
    def test_auth_and_locked_http_errors_stop_cleanly_without_retrying(self, token):
        for code in (401, 403, 423):
            with self.subTest(http_code=code):
                old = [{"id": "eBay|old", "source": "eBay", "title": "Old listing", "active": True}]
                with patch(
                    "ebay_api._json_request",
                    side_effect=ebay_api.EbayApiError(f"eBay API HTTP {code}: stopped", code),
                ) as request:
                    rows, status = ebay_api.collect(
                        {"enabled": True, "queries": ["vintage jacket", "vintage coat"]},
                        old,
                        "2026-12-29T00:00:00Z",
                    )
                self.assertEqual(status["status"], "blocked")
                self.assertEqual(request.call_count, 1)
                self.assertFalse(rows[0]["active"])
                self.assertEqual(rows[0]["availability_status"], "unverified")

    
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
        self.assertEqual(rows[0]["us_shipping_status"], "ships_to_us")
        self.assertTrue(rows[0]["api_verified"])
        self.assertEqual(request.call_count, 2)
        search_call = request.call_args_list[1]
        self.assertIn("browse/v1/item_summary/search", search_call.args[0])
        self.assertIn("filter=deliveryCountry%3AUS", search_call.args[0])
        self.assertTrue(search_call.args[1]["Authorization"].startswith("Bearer "))

    @patch.dict("os.environ", {"EBAY_CLIENT_ID": "test-id", "EBAY_CLIENT_SECRET": "test-secret"})
    @patch("ebay_api._token", return_value="test-token")
    @patch("ebay_api._json_request", side_effect=ebay_api.EbayApiError("eBay API HTTP 403: denied", 403))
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

    def test_whitespace_credentials_reports_not_configured(self):
        rows, status = ebay_api.collect(
            {"enabled": True, "queries": ["vintage jacket"]},
            [],
            "2026-12-29T00:00:00Z",
            environ={"EBAY_CLIENT_ID": "   ", "EBAY_CLIENT_SECRET": "\t\n"},
        )
        self.assertEqual(status["status"], "not_configured")
        self.assertEqual(rows, [])

    @patch.dict("os.environ", {"EBAY_CLIENT_ID": "test-id", "EBAY_CLIENT_SECRET": "test-secret"})
    @patch("ebay_api._token", return_value="test-token")
    @patch("ebay_api._json_request")
    def test_pagination_fetches_subsequent_offset_and_dedupes_queries(self, request, token):
        item_100 = {
            "itemId": "v1|100",
            "title": "Vintage jacket one",
            "itemWebUrl": "https://www.ebay.com/itm/100",
        }
        item_200 = {
            "itemId": "v1|200",
            "title": "Vintage jacket two",
            "itemWebUrl": "https://www.ebay.com/itm/200",
        }
        request.side_effect = [
            {
                "total": 2,
                "next": ebay_api.SEARCH_URL + "?offset=1",
                "itemSummaries": [item_100],
            },
            {
                "total": 2,
                "itemSummaries": [item_100, item_200],
            },
        ]
        rows, status = ebay_api.collect(
            {"enabled": True, "queries": ["vintage jacket"]},
            [],
            "2026-12-29T00:00:00Z",
        )
        self.assertEqual(status["status"], "ok")
        self.assertEqual(len(rows), 2)
        self.assertEqual(request.call_count, 2)
        self.assertIn("offset=1", request.call_args_list[1].args[0])
        dup_row = next(r for r in rows if r["url"].endswith("/100"))
        self.assertEqual(dup_row["search_queries"], ["vintage jacket"])

    @patch.dict("os.environ", {"EBAY_CLIENT_ID": "test-id", "EBAY_CLIENT_SECRET": "test-secret"})
    @patch("ebay_api._token", return_value="test-token")
    @patch("ebay_api._json_request", side_effect=ebay_api.EbayApiError("eBay API HTTP 429: limited", 429, retry_after="60"))
    def test_rate_limit_stops_immediately_without_retrying_other_queries(self, request, token):
        old = [{"id": "eBay|old", "source": "eBay", "title": "Old listing", "active": True}]
        rows, status = ebay_api.collect(
            {"enabled": True, "queries": ["vintage jacket", "vintage coat"]},
            old,
            "2026-12-29T00:00:00Z",
        )
        self.assertEqual(status["status"], "blocked")
        self.assertEqual(request.call_count, 1)
        self.assertFalse(rows[0]["active"])

    def test_json_request_rejects_non_object_payload_and_captures_retry_after(self):
        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

            def read(self):
                return b"[]"

        with patch("ebay_api.urllib.request.urlopen", return_value=FakeResponse()):
            with self.assertRaisesRegex(ebay_api.EbayApiError, "expected object"):
                ebay_api._json_request(ebay_api.SEARCH_URL, {})

        http_err = urllib.error.HTTPError(
            ebay_api.SEARCH_URL,
            429,
            "Too Many Requests",
            {"Retry-After": "120"},
            io.BytesIO(b"rate limited"),
        )
        with patch("ebay_api.urllib.request.urlopen", side_effect=http_err):
            with self.assertRaises(ebay_api.EbayApiError) as ctx:
                ebay_api._json_request(ebay_api.SEARCH_URL, {})
        exc = ctx.exception
        self.assertEqual(exc.status, 429)
        self.assertEqual(exc.retry_after, "120")
        self.assertIn("Retry-After: 120", str(exc))

    def test_malformed_listing_and_previous_rows_are_handled_safely(self):
        self.assertIsNone(ebay_api._listing(None, "now", "q"))
        self.assertIsNone(ebay_api._listing("not-a-dict", "now", "q"))
        row = ebay_api._listing(
            {
                "itemId": "v1|300",
                "title": "Vintage denim jacket",
                "itemWebUrl": "https://www.ebay.com/itm/300",
                "price": "bad",
                "image": "bad",
                "shippingOptions": [None],
                "itemLocation": {"city": "   ", "stateOrProvince": "MD"},
            },
            "now",
            "q",
        )
        self.assertIsNotNone(row)
        self.assertIsNone(row["price"])
        self.assertIsNone(row["ship"])
        self.assertEqual(row["image"], "")
        self.assertEqual(row["location"], "MD")

    @patch("ebay_api._json_request", return_value={"access_token": "   "})
    def test_blank_access_token_raises_ebay_api_error(self, request):
        with self.assertRaises(ebay_api.EbayApiError):
            ebay_api._token("test-id", "test-secret")

    @patch.dict("os.environ", {"EBAY_CLIENT_ID": "test-id", "EBAY_CLIENT_SECRET": "test-secret"})
    @patch("ebay_api._token", return_value="test-token")
    @patch("ebay_api._json_request")
    def test_partial_query_error_preserves_earlier_results(self, request, token):
        request.side_effect = [
            {
                "itemSummaries": [{
                    "itemId": "v1|400",
                    "title": "Vintage wool coat",
                    "itemWebUrl": "https://www.ebay.com/itm/400",
                }]
            },
            ebay_api.EbayApiError("eBay API HTTP 503: unavailable", 503),
        ]
        rows, status = ebay_api.collect(
            {"enabled": True, "queries": ["vintage jacket", "vintage coat"]},
            [None, {"source": "eBay", "id": "old", "title": "Old","url": "https://www.ebay.com/itm/999",  "active": True}],
            "2026-12-29T00:00:00Z",
        )
        self.assertEqual(status["status"], "ok")
        self.assertIn("partial error", status["message"])
        self.assertTrue(any(r.get("url", "").endswith("/400") for r in rows))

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
