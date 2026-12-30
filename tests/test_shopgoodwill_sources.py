import json
from pathlib import Path
import unittest


SOURCES_PATH = Path(__file__).resolve().parent.parent / "sources.json"


class TestShopGoodwillSources(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with SOURCES_PATH.open("r", encoding="utf-8") as fh:
            cls.data = json.load(fh)
        cls.config = cls.data["shopgoodwill"]

    def test_shopgoodwill_safety_and_fallback_config(self):
        self.assertIs(self.config["enabled"], False)
        self.assertEqual(self.config["collection_method"], "search_link_fallback")
        self.assertIs(self.config["anti_bot_bypass"], False)
        self.assertIs(self.config["requires_commercial_access"], False)
        self.assertIs(self.config["stop_on_access_challenge"], True)
        self.assertIs(self.config["rss_available"], False)

    def test_categories_exact_and_exclude_baby_me(self):
        expected = {"Outfits", "On top", "Bottom Bitches", "Bags Baby", "Twinkle Toes"}
        categories = self.config["categories"]
        self.assertEqual(set(categories.keys()), expected)
        self.assertNotIn("baby me", categories)
        self.assertIn("baby me", self.config["excluded_boards"])

    def test_queries_deduplicated_clean_and_match_union(self):
        queries = self.config["queries"]
        self.assertTrue(queries)
        self.assertEqual(len(queries), len(set(queries)))
        for term in queries:
            self.assertNotIn('"', term)
            self.assertNotIn("baby me", term.lower())

        union = set()
        for terms in self.config["categories"].values():
            union.update(terms)
        self.assertEqual(set(queries), union)

    def test_required_keyword_groups_present(self):
        joined = " ".join(self.config["queries"]).lower()
        required = [
            "y2k",
            "denim",
            "flare",
            "mini skirt",
            "maxi skirt",
            "camo",
            "leopard",
            "lace",
            "boho",
            "pleated",
            "distressed",
            "jorts",
            "jnco",
            "southpole",
            "handbag",
            "boot",
            "clutch",
        ]
        for keyword in required:
            with self.subTest(keyword=keyword):
                self.assertIn(keyword, joined)


if __name__ == "__main__":
    unittest.main()  # i
