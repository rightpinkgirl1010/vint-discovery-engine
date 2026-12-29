"""Regression tests for the public three-marketplace search directory."""
import json
import pathlib
import re
import unittest
from urllib.parse import parse_qs, unquote_plus, urlparse

ROOT = pathlib.Path(__file__).resolve().parent.parent
FEATURED = ROOT / "data" / "featured.json"
SOURCES = ROOT / "sources.json"
INDEX = ROOT / "index.html"

EXPECTED_HOSTS = {
    "eBay": {"www.ebay.com", "ebay.com"},
    "Mercari": {"www.mercari.com", "mercari.com"},
    "Depop": {"www.depop.com", "depop.com"},
}
QUERY_KEYS = {"eBay": "_nkw", "Mercari": "keyword", "Depop": "q"}
EXCLUDED = re.compile(r"\b(?:sean|akademiks)\b", re.IGNORECASE)


class MarketplaceSearchDirectoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.featured = json.loads(FEATURED.read_text(encoding="utf-8"))
        cls.searches = cls.featured.get("searches", [])
        cls.sources = json.loads(SOURCES.read_text(encoding="utf-8"))
        cls.index = INDEX.read_text(encoding="utf-8")

    def test_only_depop_mercari_and_ebay_are_in_the_search_directory(self):
        platforms = {
            item.get("name", "").split(" · ", 1)[0]
            for item in self.searches
            if " · " in item.get("name", "")
        }
        self.assertEqual(platforms, set(EXPECTED_HOSTS))

    def test_every_term_has_a_valid_live_link_on_all_three_platforms(self):
        by_term = {}
        for item in self.searches:
            name = item.get("name", "")
            self.assertIn(" · ", name)
            platform, term = name.split(" · ", 1)
            self.assertIn(platform, EXPECTED_HOSTS)
            parsed = urlparse(item.get("url", ""))
            self.assertEqual(parsed.scheme, "https")
            self.assertIn(parsed.hostname, EXPECTED_HOSTS[platform])
            params = parse_qs(parsed.query)
            self.assertIn(QUERY_KEYS[platform], params)
            query = item.get("query", "")
            self.assertTrue(query)
            self.assertNotIn(" · ", query)
            self.assertEqual(query, " ".join(query.split()))
            self.assertEqual(params[QUERY_KEYS[platform]][0], query)
            by_term.setdefault(term, set()).add(platform)

        self.assertGreaterEqual(len(by_term), 310)
        self.assertTrue(by_term)
        self.assertTrue(all(platforms == set(EXPECTED_HOSTS) for platforms in by_term.values()))
        self.assertEqual(len(self.searches), len(by_term) * len(EXPECTED_HOSTS))
        first_batch_platforms = {
            item["name"].split(" · ", 1)[0]
            for item in self.searches[:48]
        }
        self.assertEqual(first_batch_platforms, set(EXPECTED_HOSTS))

    def test_disallowed_brand_terms_are_absent(self):
        for item in self.searches:
            haystack = item.get("name", "") + " " + unquote_plus(item.get("url", ""))
            self.assertIsNone(EXCLUDED.search(haystack), haystack)

    def test_core_vintage_searches_remain_available(self):
        terms = {
            item["name"].split(" · ", 1)[1]
            for item in self.searches
            if " · " in item.get("name", "")
        }
        for required in (
            "FUBU jackets",
            "Phat Farm denim",
            "Rocawear jackets",
            "Wu Wear tees",
            "vintage Coach bags",
            "Dooney Bourke bags",
            "Brighton handbags",
            "leather boots size 10",
            "women shoes size 10",
            "women shoes size 12",
            "women boots size 10",
            "women boots size 11",
            "women boots size 12",
            "wide width shoes size 10",
            "wide width boots size 11",
            "Ecko Unltd vintage jeans",
            "Brahmin vintage handbags",
        ):
            with self.subTest(term=required):
                self.assertIn(required, terms)

    def test_quick_brand_filters_include_added_vintage_labels(self):
        for brand in ("Ecko Unltd", "Brahmin", "Karl Kani", "Avirex", "Wu Wear"):
            with self.subTest(brand=brand):
                self.assertIn("'" + brand + "'", self.index)

    def test_quick_shoe_size_filters_cover_ten_through_twelve(self):
        for term in (
            "women shoes size 10",
            "women shoes size 11",
            "women shoes size 12",
            "women boots size 10",
            "women boots size 11",
            "women boots size 12",
        ):
            with self.subTest(term=term):
                self.assertIn("'" + term + "'", self.index)

    def test_website_reports_real_collection_limits_for_each_marketplace(self):
        self.assertIn("<b>eBay</b>", self.index)
        self.assertIn("official Browse API", self.index)
        self.assertIn("<b>Depop</b>", self.index)
        self.assertIn("<b>Mercari</b>", self.index)
        self.assertIn("automated scraping requires express written authorization", self.index.lower())
        self.assertIn("bars automated tools not provided by mercari", self.index.lower())
        self.assertIn("depophelp.zendesk.com", self.index)
        self.assertIn("mercari.com/us/help_center/topics/account/policies/prohibited-conduct", self.index)
        self.assertTrue(self.sources["ebay"]["enabled"])
        self.assertEqual(self.sources["ebay"]["collection_method"], "official_browse_api")
        self.assertFalse(self.sources["depop"]["enabled"])
        self.assertFalse(self.sources["mercari"]["enabled"])

    def test_website_exposes_three_platform_filter_and_custom_search(self):
        selector = re.search(r'<select id="marketPlatform">(.*?)</select>', self.index, re.DOTALL)
        self.assertIsNotNone(selector)
        options = selector.group(1)
        self.assertIn('<option>eBay</option>', options)
        self.assertIn('<option>Mercari</option>', options)
        self.assertIn('<option>Depop</option>', options)
        self.assertNotIn('<option>Poshmark</option>', options)
        self.assertNotIn('<option>Vinted</option>', options)
        self.assertIn('id="marketQuickQuery"', self.index)
        self.assertIn('id="runMarketSearch"', self.index)
        self.assertIn("runMarketplaceSearch()", self.index)
        self.assertIn("visibleLimit=48", self.index)
        self.assertIn('id="marketSearchMore"', self.index)
        self.assertIn("marketSearchesExpanded=false", self.index)
        self.assertIn("https://www.ebay.com/sch/i.html?_nkw='+encoded", self.index)
        self.assertIn("https://www.mercari.com/search/?keyword='+encoded", self.index)
        self.assertIn("https://www.depop.com/search/?q='+encoded", self.index)


if __name__ == "__main__":
    unittest.main()
