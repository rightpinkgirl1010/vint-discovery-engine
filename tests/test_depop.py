import pathlib
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import depop


class DepopTests(unittest.TestCase):
    def test_parse_products_uses_shared_listing_shape(self):
        [listing] = depop.parse_products({
            "products": [{
                "id": 123,
                "slug": "vintage-jacket",
                "pricing": {"original_price": {"total_price": "42.00", "currency_code": "USD"}},
                "preview": {"640": "https://images.example/jacket.jpg"},
                "sizes": ["M", "L"],
                "brand_name": "Vintage Brand",
            }]
        }, "checked-time")
        self.assertEqual(listing["id"], "depop|123")
        self.assertEqual(listing["platform"], "Depop")
        self.assertEqual(listing["source"], "Depop")
        self.assertEqual(listing["url"], "https://www.depop.com/products/vintage-jacket/")
        self.assertEqual(listing["size"], "M, L")

    def test_rejects_external_product_url(self):
        self.assertEqual(depop.parse_products({
            "products": [{
                "id": 1, "slug": "item",
                "url": "https://depop.com.attacker.test/item"
            }]
        }, "now"), [])

    def test_disabled_source_preserves_previous(self):
        previous = [{"id": "depop|old", "source": "Depop"}]
        listings, status = depop.collect({"enabled": False}, previous, "now")
        self.assertEqual(listings, previous)
        self.assertEqual(status["status"], "off")

    def test_invalid_config_preserves_previous(self):
        previous = [{"id": "depop|old", "source": "Depop"}]
        listings, status = depop.collect(
            {"enabled": True, "queries": "not-a-list"}, previous, "now"
        )
        self.assertEqual(listings, previous)
        self.assertEqual(status["status"], "error")

    def test_robots_refusal_preserves_previous_without_launching_browser(self):
        previous = [{"id": "depop|old", "source": "Depop"}]
        with mock.patch("connectors.allowed", return_value=False):
            listings, status = depop.collect(
                {"enabled": True, "queries": ["vintage jacket"], "max_scrolls": 0},
                previous, "now"
            )
        self.assertEqual(listings, previous)
        self.assertEqual(status["status"], "error")
        self.assertIn("robots.txt", status["message"])


if __name__ == "__main__":
    unittest.main()
