import unittest
import marketplace_collectors as mc

class MarketplaceCollectorTests(unittest.TestCase):
    def test_parse_valid_listing_for_each_marketplace(self):
        cases = {"Poshmark": "/listing/vintage-black-lace-top-123",
                 "Mercari": "/us/item/m123456789",
                 "Vinted": "/items/123456789-vintage-top"}
        for platform, path in cases.items():
            with self.subTest(platform=platform):
                rows = mc.parse_cards([{"href": path, "title": "Vintage black lace top",
                    "price": "$24.50", "image": "https://images.example/item.jpg"}],
                    platform, "2026-12-28T00:00:00Z")
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0]["platform"], platform)
                self.assertEqual(rows[0]["price"], "24.50")
                self.assertTrue(rows[0]["active"])
                self.assertEqual(rows[0]["availability_status"], "active")
    def test_rejects_external_and_non_listing_links(self):
        rows = mc.parse_cards([
            {"href": "https://example.com/listing/1", "title": "Fake listing", "price": "$10"},
            {"href": "/search?query=lace", "title": "Search results", "price": "$10"}],
            "Poshmark", "now")
        self.assertEqual(rows, [])

    def test_enabled_collector_requires_explicit_authorization_flag(self):
        old = [{"id": "poshmark|old", "source": "Poshmark", "url": "https://poshmark.com/listing/old",
                "title": "Old listing", "active": True}]
        # The authorization guard runs before importing or launching Playwright.
        rows, statuses = mc.collect({"poshmark": {"enabled": True, "queries": ["lace"]}}, old, "now")
        self.assertEqual(statuses[0]["status"], "blocked")
        self.assertFalse(rows[0]["active"])
        self.assertEqual(rows[0]["availability_status"], "unverified")

    def test_missing_price_is_not_invented(self):
        rows = mc.parse_cards([{"href": "/us/item/123", "title": "Vintage jacket",
            "price": "Price unavailable"}], "Mercari", "now")
        self.assertEqual(len(rows), 1)
        self.assertIsNone(rows[0]["price"])

if __name__ == "__main__":
    unittest.main()
