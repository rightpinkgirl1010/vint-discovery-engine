import unittest
import marketplace_collectors as mc
import marketplace_catalog as catalog


class MarketplaceCollectorTests(unittest.TestCase):
    def test_parse_valid_listing_for_each_marketplace(self):
        cases = {
            "eBay": ("/itm/vintage-black-lace-top/123456789012", "https://i.ebayimg.com/images/g/photo/s-l1600.jpg"),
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
                self.assertEqual(rows[0]["image"], image)
                self.assertTrue(rows[0]["active"])
                self.assertEqual(rows[0]["availability_status"], "active")

    def test_rejects_external_and_non_listing_links(self):
        rows = mc.parse_cards([
            {"href": "https://example.com/listing/1", "title": "Fake listing", "price": "$10"},
            {"href": "/sch/i.html?_nkw=lace", "title": "Search results", "price": "$10"}],
            "eBay", "now")
        self.assertEqual(rows, [])

    def test_rejects_credentials_and_non_https_image_urls(self):
        rows = mc.parse_cards([{
            "href": "/itm/vintage-top/123", "title": "Vintage top", "price": "$10",
            "image": "http://images.example/top.jpg"
        }], "eBay", "now")
        self.assertEqual(rows[0]["image"], "")

    def test_enabled_collector_requires_explicit_authorization_flag(self):
        old = [{"id": "ebay|old", "source": "eBay", "url": "https://www.ebay.com/itm/old",
                "title": "Old listing", "active": True}]
        # The authorization guard runs before importing or launching Playwright.
        rows, statuses = mc.collect({"ebay": {"enabled": True, "queries": ["lace"]}}, old, "now")
        self.assertEqual(statuses[0]["status"], "blocked")
        self.assertFalse(rows[0]["active"])
        self.assertEqual(rows[0]["availability_status"], "unverified")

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

    def test_ebay_access_block_is_not_advertised_as_automatic_collection(self):
        capabilities = catalog.get_capabilities("eBay")
        self.assertFalse(capabilities["automaticCollectionAvailable"])
        self.assertEqual(capabilities["status"], "search_link_only")
        self.assertIn("ebay.com/sch/", catalog.search_url("eBay", "vintage goth jacket"))

    def test_other_restricted_marketplaces_keep_manual_search_fallback(self):
        for name in ("Depop", "Mercari", "Vinted", "Etsy"):
            with self.subTest(marketplace=name):
                capabilities = catalog.get_capabilities(name)
                self.assertFalse(capabilities["automaticCollectionAvailable"])
                self.assertTrue(capabilities["manualImportAvailable"])


if __name__ == "__main__":
    unittest.main()
