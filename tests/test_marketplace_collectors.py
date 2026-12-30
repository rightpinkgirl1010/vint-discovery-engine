import pathlib
import sys
import unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import marketplace_collectors as mc
import marketplace_catalog as catalog


class MarketplaceCollectorTests(unittest.TestCase):
    def test_parse_valid_listing_for_each_marketplace(self):
        cases = {
            "Poshmark": ("/listing/vintage-black-lace-top-123", "https://poshmark.com/image.jpg"),
            "Mercari": ("/us/item/m123456789", "https://mercari.com/image.jpg"),
            "Vinted": ("/items/123456789-vintage-top", "https://vinted.com/image.jpg"),
        }
        for platform, (path, image) in cases.items():
            with self.subTest(platform=platform):
                rows = mc.parse_cards([{"href": path, "title": "Vintage black lace top",
                    "price": "$24.50", "image": image}], platform, "2026-12-28T00:00:00Z")
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0]["platform"], platform)
                self.assertEqual(rows[0]["price"], "24.50")
                self.assertEqual(rows[0]["price_currency"], "USD")
                self.assertEqual(rows[0]["image"], image)
                self.assertTrue(rows[0]["active"])
                self.assertEqual(rows[0]["availability_status"], "active")

    def test_rejects_external_and_non_listing_links(self):
        rows = mc.parse_cards([
            {"href": "https://example.com/listing/1", "title": "Fake listing", "price": "$10"},
            {"href": "/sch/i.html?_nkw=lace", "title": "Search results", "price": "$10"}],
            "Poshmark", "now")
        self.assertEqual(rows, [])

    def test_rejects_credentials_and_non_https_image_urls(self):
        rows = mc.parse_cards([{
            "href": "/listing/vintage-top-123", "title": "Vintage top", "price": "$10",
            "image": "http://images.example/top.jpg"
        }], "Poshmark", "now")
        self.assertEqual(rows[0]["image"], "")

    def test_ebay_routes_to_official_api_and_never_to_rendered_search(self):
        from unittest.mock import patch
        with patch("ebay_api.collect", return_value=([], {
            "name": "eBay", "status": "not_configured", "count": 0,
            "message": "Missing credentials", "checked": "now"
        })) as api_collect:
            rows, statuses = mc.collect({"ebay": {"enabled": True, "queries": ["lace"]}}, [], "now")
        api_collect.assert_called_once()
        self.assertNotIn("eBay", mc.PLATFORMS)
        self.assertEqual(rows, [])
        self.assertEqual(statuses[0]["status"], "not_configured")

    def test_marketplace_results_filter_opaque_bundles(self):
        from unittest.mock import patch
        mystery = {
            "id": "ebay|mystery", "source": "eBay",
            "title": "Vintage mystery clothing bundle",
            "description": "Random items chosen by seller.",
            "url": "https://www.ebay.com/itm/123",
        }
        status = {"name": "eBay", "status": "ok", "count": 1, "message": "1 item", "checked": "now"}
        with patch("ebay_api.collect", return_value=([mystery], status)):
            rows, statuses = mc.collect({"ebay": {"enabled": True}}, [], "now")
        self.assertEqual(rows, [])
        self.assertEqual(statuses[0]["name"], "eBay")

    def test_disabled_source_preserves_previous(self):
        previous = [{"id": "ebay|old", "source": "eBay", "active": True}]
        rows, statuses = mc.collect({"ebay": {"enabled": False}}, previous, "now")
        self.assertEqual([row["id"] for row in rows], ["ebay|old"])
        self.assertFalse(rows[0]["active"])
        self.assertEqual(statuses[0]["status"], "off")

    def test_missing_price_is_not_invented(self):
        rows = mc.parse_cards([{"href": "/us/item/123", "title": "Vintage jacket",
            "price": "Price unavailable"}], "Mercari", "now")
        self.assertEqual(len(rows), 1)
        self.assertIsNone(rows[0]["price"])

    def test_query_rotation_covers_more_than_first_batch(self):
        queries = [f"query {index}" for index in range(20)]
        first = mc._select_queries(queries, 8, "2026-12-28T00:00:00Z")
        second = mc._select_queries(queries, 8, "2026-12-28T01:00:00Z")
        self.assertEqual(len(first), 8)
        self.assertEqual(len(second), 8)
        self.assertNotEqual(first, second)
        self.assertEqual(len(set(first + second)), 16)

    def test_ebay_official_api_is_available_after_credentials_and_approval(self):
        capabilities = catalog.get_capabilities("eBay")
        self.assertTrue(capabilities["automaticCollectionAvailable"])
        self.assertEqual(capabilities["status"], "credentials_required")
        self.assertIn("ebay.com/sch/", catalog.search_url("eBay", "vintage goth jacket"))

def test_etsy_uses_zero_key_search_link_fallback(self):
    capabilities = catalog.get_capabilities("Etsy")
    self.assertFalse(capabilities["automaticCollectionAvailable"])
    self.assertFalse(capabilities["authenticationRequired"])
    self.assertEqual(capabilities["status"], "search_link_only")
    self.assertTrue(capabilities["manualImportAvailable"])
    self.assertIn("etsy.com/search", catalog.search_url("Etsy", "vintage coach bag"))

    def test_other_restricted_marketplaces_keep_manual_search_fallback(self):
        for name in ("Depop", "Mercari", "Vinted"):
            with self.subTest(marketplace=name):
                capabilities = catalog.get_capabilities(name)
                self.assertFalse(capabilities["automaticCollectionAvailable"])
                self.assertTrue(capabilities["manualImportAvailable"])


if __name__ == "__main__":
    unittest.main()
