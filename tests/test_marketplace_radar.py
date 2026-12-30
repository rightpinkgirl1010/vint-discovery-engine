"""Regression tests for the expanded vintage deal-hunting radar."""
import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


class MarketplaceRadarTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.featured = json.loads((ROOT / "data" / "featured.json").read_text(encoding="utf-8"))
        cls.sources = json.loads((ROOT / "sources.json").read_text(encoding="utf-8"))

    def test_search_directory_has_twelve_destinations(self):
        expected = {"eBay", "Mercari", "Depop", "Poshmark", "Grailed", "Etsy", "The RealReal", "ShopGoodwill", "GoodwillFinds", "OfferUp", "Facebook Marketplace", "Craigslist DC/MD"}
        actual = {row["name"].split(" · ", 1)[0] for row in self.featured["searches"]}
        self.assertEqual(actual, expected)

    def test_search_directory_count_matches_payload(self):
        rows = self.featured["searches"]
        self.assertEqual(self.featured["searches_total"], len(rows))
        self.assertGreaterEqual(len(rows), 3800)
        keys = [(row["name"], row["url"]) for row in rows]
        self.assertEqual(len(keys), len(set(keys)))

    def test_specialist_plus_size_feeds_are_present_as_trials(self):
        by_name = {row["name"]: row for row in self.sources["feeds"]}
        expected = [
            "BOMB PLUS VINTAGE — Plus Size",
            "More To Love — Vintage Plus Size",
            "Lost Girls Vintage — Plus Size",
            "Vida Antigua — Plus Size Vintage",
            "Proud Mary Fashion — Vintage & Plus",
            "Flying Apple Vintage — XXL",
            "Bawdy Plus — Plus Size Vintage",
            "Lost Girls Vintage — Vintage Bags",
            "Another Time Vintage — Handbags",
            "Quirky Finds — Vintage Leather Purses",
            "The Bricolage — Preloved Purses",
            "Metro Retro Vintage — Bags & Purses",
            "Ethel Lee Vintage — Handbags",
        ]
        for name in expected:
            self.assertIn(name, by_name)
            self.assertTrue(by_name[name].get("trial"))

    def test_ebay_official_api_search_queue_includes_deal_hunting_terms(self):
        ebay = self.sources["ebay"]
        queries = {query.casefold() for query in ebay["queries"] + ebay.get("priority_queries", [])}
        self.assertGreaterEqual(len(queries), 300)
        self.assertIn("unbranded vintage leather handbag", queries)
        self.assertIn("plus size vintage 2x", queries)
        self.assertIn("vintage men's baggy jeans", queries)
        self.assertEqual(ebay["priority_searches_per_run"], 6)
        self.assertEqual(ebay["max_searches_per_run"], 2)
        self.assertGreaterEqual(ebay["max_total_searches_per_run"], 8)

    def test_opaque_mystery_bundles_are_not_featured(self):
        for row in self.featured.get("listings", []):
            if "mystery" in str(row.get("title", "")).casefold():
                description = str(row.get("description", "")).casefold()
                self.assertTrue((("10-piece" in description or "ten-piece" in description) and all(word in description for word in ("shirts", "pants", "jackets"))) or any(phrase in description for phrase in ("all pieces shown", "contents are shown", "contents is shown", "itemized contents")))


if __name__ == "__main__":
    unittest.main()
