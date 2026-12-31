import json
import unittest

import search_config as sc


class TestSearchConfig(unittest.TestCase):
    def test_storage_key_isolation(self):
        self.assertEqual(sc.SEARCH_CONFIG_KEY, "attic-radar-search-config")
        self.assertNotEqual(sc.SEARCH_CONFIG_KEY, "attic-radar-favorites")
        self.assertNotEqual(sc.SEARCH_CONFIG_KEY, "attic-radar-feedback")
        self.assertIn("attic-radar-favorites", sc.SEPARATE_STORAGE_KEYS)
        self.assertIn("attic-radar-feedback", sc.SEPARATE_STORAGE_KEYS)
        sc.assert_storage_key_isolation()

    def test_defaults_match_frontend_schema(self):
        cfg = sc.default_search_config()
        self.assertEqual(cfg["version"], 1)
        self.assertEqual(cfg["location"]["city"], "Frederick")
        self.assertEqual(cfg["location"]["state"], "MD")
        self.assertEqual(
            cfg["location"]["postalCodes"], ["21701", "21702", "21703", "21704"]
        )
        self.assertEqual(cfg["location"]["radiusMiles"], 50)
        self.assertEqual(cfg["keywords"]["include"], [])
        self.assertEqual(cfg["keywords"]["exclude"], ["Sean", "Akademiks"])
        self.assertEqual(cfg["filters"]["categories"], [])
        self.assertIsNone(cfg["filters"]["minPrice"])
        self.assertIsNone(cfg["filters"]["maxPrice"])
        self.assertEqual(cfg["filters"]["photoStatus"], "all")

    def test_normalize_clamps_and_deduplicates(self):
        normalized = sc.normalize_search_config(
            {
                "version": 99,
                "location": {
                    "city": "  Baltimore  ",
                    "state": "md",
                    "postalCodes": ["21201", "21201", "bad", "21202"],
                    "radiusMiles": 999,
                },
                "keywords": {
                    "include": [" Coach ", "coach", "Leather", ""],
                    "exclude": [],
                },
                "filters": {
                    "categories": ["Handbag", "invalid", "SHOE", "handbag"],
                    "minPrice": "12.50",
                    "maxPrice": -5,
                    "photoStatus": "YES",
                },
            }
        )
        self.assertEqual(normalized["version"], 1)
        self.assertEqual(normalized["location"]["city"], "Baltimore")
        self.assertEqual(normalized["location"]["state"], "MD")
        self.assertEqual(normalized["location"]["postalCodes"], ["21201", "21202"])
        self.assertEqual(normalized["location"]["radiusMiles"], 250)
        self.assertEqual(normalized["keywords"]["include"], ["Coach", "Leather"])
        self.assertEqual(normalized["keywords"]["exclude"], [])
        self.assertEqual(normalized["filters"]["categories"], ["handbag", "shoe"])
        self.assertEqual(normalized["filters"]["minPrice"], 12.5)
        self.assertIsNone(normalized["filters"]["maxPrice"])
        self.assertEqual(normalized["filters"]["photoStatus"], "yes")

    def test_validate_rejects_mixed_storage_keys_and_bad_bounds(self):
        errors = sc.validate_search_config(
            {
                "version": 2,
                "attic-radar-favorites": ["id-1"],
                "location": {"state": "Maryland", "postalCodes": ["1234"], "radiusMiles": 0},
                "filters": {"minPrice": 50, "maxPrice": 20, "photoStatus": "maybe"},
            }
        )
        self.assertTrue(any("attic-radar-favorites" in e for e in errors))
        self.assertTrue(any("version" in e for e in errors))
        self.assertTrue(any("state" in e for e in errors))
        self.assertTrue(any("postal code" in e for e in errors))
        self.assertTrue(any("radiusMiles" in e for e in errors))
        self.assertTrue(any("filters.minPrice cannot exceed filters.maxPrice" in e for e in errors))
        self.assertTrue(any("photoStatus" in e for e in errors))

    def test_export_and_import_round_trip(self):
        cfg = sc.normalize_search_config(
            {
                "location": {"city": "Frederick", "state": "MD", "postalCodes": ["21701"]},
                "keywords": {"include": ["silk"]},
                "filters": {"categories": ["clothing"], "minPrice": 10, "maxPrice": 100},
            }
        )
        exported = sc.export_search_config(cfg, exported_at="2026-12-29T12:00:00Z")
        self.assertEqual(exported["exportedAt"], "2026-12-29T12:00:00Z")

        reimported = sc.import_search_config(json.dumps(exported))
        self.assertEqual(reimported, cfg)

        wrapped = sc.import_search_config({"version": 1, "config": cfg})
        self.assertEqual(wrapped, cfg)

    def test_import_rejects_oversized_and_separate_keys(self):
        with self.assertRaises(ValueError):
            sc.import_search_config("x" * 100, max_bytes=10)
        with self.assertRaises(ValueError):
            sc.import_search_config({"version": 1, "attic-radar-feedback": {}})

    def test_matches_search_config(self):
        cfg = sc.normalize_search_config(
            {
                "keywords": {"include": ["leather"], "exclude": ["sean"]},
                "filters": {
                    "categories": ["handbag"],
                    "minPrice": 20,
                    "maxPrice": 120,
                    "photoStatus": "yes",
                },
            }
        )
        good = {
            "title": "Vintage Black Leather Shoulder Bag",
            "category": "handbag",
            "price": 45,
            "image": "https://example.com/bag.jpg",
        }
        excluded = dict(good, title="Sean John Leather Bag")
        too_expensive = dict(good, price=200)
        no_photo = {k: v for k, v in good.items() if k != "image"}

        self.assertTrue(sc.matches_search_config(good, cfg))
        self.assertFalse(sc.matches_search_config(excluded, cfg))
        self.assertFalse(sc.matches_search_config(too_expensive, cfg))
        self.assertFalse(sc.matches_search_config(no_photo, cfg))


if __name__ == "__main__":
    unittest.main()
