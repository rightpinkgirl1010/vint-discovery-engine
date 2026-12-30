"""Regression tests for the expanded multi-marketplace search directory."""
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
    "Poshmark": {"poshmark.com", "www.poshmark.com"},
    "Grailed": {"www.grailed.com", "grailed.com"},
    "Etsy": {"www.etsy.com", "etsy.com"},
    "The RealReal": {"www.therealreal.com", "therealreal.com"},
    "ShopGoodwill": {"shopgoodwill.com", "www.shopgoodwill.com"},
    "GoodwillFinds": {"www.goodwillfinds.com", "goodwillfinds.com"},
    "OfferUp": {"offerup.com", "www.offerup.com"},
    "Facebook Marketplace": {"www.facebook.com", "facebook.com"},
    "Craigslist DC/MD": {"washingtondc.craigslist.org"},
}
QUERY_KEYS = {
    "eBay": "_nkw", "Mercari": "keyword", "Depop": "q", "Poshmark": "query",
    "Grailed": "query", "Etsy": "q", "The RealReal": "keywords",
    "ShopGoodwill": "st", "GoodwillFinds": "q", "OfferUp": "q",
    "Facebook Marketplace": "query", "Craigslist DC/MD": "query",
}
EXCLUDED = re.compile(r"\\b(?:sean|akademiks)\\b", re.IGNORECASE)


class MarketplaceSearchDirectoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.featured = json.loads(FEATURED.read_text(encoding="utf-8"))
        cls.searches = cls.featured.get("searches", [])
        cls.sources = json.loads(SOURCES.read_text(encoding="utf-8"))
        cls.index = INDEX.read_text(encoding="utf-8")

    def test_all_twelve_destinations_are_in_the_search_directory(self):
        platforms = {item.get("name", "").split(" · ", 1)[0] for item in self.searches if " · " in item.get("name", "")}
        self.assertEqual(platforms, set(EXPECTED_HOSTS))
        self.assertEqual(self.featured.get("searches_total"), len(self.searches))
        self.assertGreaterEqual(len(self.searches), 3800)

    def test_every_search_link_has_the_correct_host_and_query(self):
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
        self.assertGreaterEqual(len(by_term), 450)
        self.assertTrue(all(len(platforms) >= 3 for platforms in by_term.values()))
        self.assertGreaterEqual(sum(1 for platforms in by_term.values() if platforms == set(EXPECTED_HOSTS)), 150)

    def test_disallowed_brand_terms_are_absent(self):
        for item in self.searches:
            haystack = item.get("name", "") + " " + unquote_plus(item.get("url", ""))
            self.assertIsNone(EXCLUDED.search(haystack), haystack)

    def test_core_vintage_searches_remain_available(self):
        terms = {item["name"].split(" · ", 1)[1] for item in self.searches if " · " in item.get("name", "")}
        for required in (
            "FUBU jackets", "Phat Farm denim", "Rocawear jackets", "Wu Wear tees",
            "vintage Coach bags", "Dooney Bourke bags", "Brighton handbags",
            "leather boots size 10", "women shoes size 12", "Ecko Unltd vintage jeans",
            "Brahmin vintage handbags", "unbranded vintage leather handbag",
            "plus size vintage 2X", "vintage men's baggy jeans",
        ):
            with self.subTest(term=required):
                self.assertIn(required, terms)

    def test_collection_policy_remains_truthful(self):
        self.assertIn("<b>eBay</b>", self.index)
        self.assertIn("official Browse API", self.index)
        self.assertIn("<b>Depop</b>", self.index)
        self.assertIn("<b>Mercari</b>", self.index)
        self.assertIn("Automated collection remains off", self.index)
        self.assertTrue(self.sources["ebay"]["enabled"])
        self.assertEqual(self.sources["ebay"]["collection_method"], "official_browse_api")
        self.assertFalse(self.sources["depop"]["enabled"])
        self.assertFalse(self.sources["mercari"]["enabled"])

    def test_website_exposes_twelve_platform_filter_and_custom_search(self):
        selector = re.search(r'<select id="marketPlatform">(.*?)</select>', self.index, re.DOTALL)
        self.assertIsNotNone(selector)
        options = selector.group(1)
        for platform in EXPECTED_HOSTS:
            self.assertIn(f"<option>{platform}</option>", options)
        self.assertIn('id="marketQuickQuery"', self.index)
        self.assertIn('id="runMarketSearch"', self.index)
        self.assertIn("runMarketplaceSearch()", self.index)
        self.assertIn("visibleLimit=48", self.index)
        self.assertIn('id="marketSearchMore"', self.index)
        self.assertIn("marketSearchesExpanded=false", self.index)
        self.assertIn("Search all 12", self.index)


if __name__ == "__main__":
    unittest.main()
