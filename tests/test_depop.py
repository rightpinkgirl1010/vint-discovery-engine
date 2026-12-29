import pathlib
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import depop


class DepopTests(unittest.TestCase):

    def test_query_window_rotates_and_wraps_without_repeating_a_batch(self):
        queries = ["one", "two", "three", "four", "five"]
        first, offset = depop._query_window(queries, 0, 2)
        second, offset = depop._query_window(queries, offset, 2)
        third, offset = depop._query_window(queries, offset, 2)
        self.assertEqual(first, ["one", "two"])
        self.assertEqual(second, ["three", "four"])
        self.assertEqual(third, ["five", "one"])
        self.assertEqual(offset, 1)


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

    def test_parses_wrapped_product_response_and_alternate_image_fields(self):
        [listing] = depop.parse_products({
            "data": {"results": [{"product_id": 456, "name": "Vintage boots",
                "permalink": "vintage-boots", "price": {"amount": "35", "currency": "USD"},
                "images": [{"url": "//images.example/boots.jpg"}], "brand": {"name": "Archive"}}]}
        }, "now")
        self.assertEqual(listing["id"], "depop|456")
        self.assertEqual(listing["image"], "https://images.example/boots.jpg")
        self.assertEqual(listing["brand"], "Archive")
        self.assertEqual(listing["price"], "35")

    def test_extracts_nested_full_size_depop_media_shapes(self):
        self.assertEqual(
            depop._first_image({"media": {"variants": [{"secure_url": "//cdn.example/full.jpg"}]}}),
            "https://cdn.example/full.jpg",
        )
        self.assertEqual(
            depop._first_image({"pictures": [{"displayUrl": "https://cdn.example/photo.webp"}]}),
            "https://cdn.example/photo.webp",
        )

    def test_uses_later_image_field_when_preview_is_unusable_and_keeps_fallbacks(self):
        [listing] = depop.parse_products({
            "products": [{
                "id": 789, "slug": "fubu-shirt",
                "preview": {"placeholder": "not-an-image"},
                "images": [
                    {"url": "//cdn.example/first.jpg"},
                    {"original_url": "https://cdn.example/second.jpg"},
                ],
            }]
        }, "now")
        self.assertEqual(listing["image"], "https://cdn.example/first.jpg")
        self.assertEqual(listing["images"], [
            "https://cdn.example/first.jpg",
            "https://cdn.example/second.jpg",
        ])

    def test_rejects_non_https_or_non_url_image_values(self):
        self.assertEqual(depop._first_image("javascript:alert(1)"), "")
        self.assertEqual(depop._first_image("not-a-url"), "")

    def test_rejects_external_product_url(self):
        self.assertEqual(depop.parse_products({
            "products": [{
                "id": 1, "slug": "item",
                "url": "https://depop.com.attacker.test/item"
            }]
        }, "now"), [])

    @mock.patch("depop.connectors.allowed", return_value=True)
    @mock.patch("time.sleep")
    @mock.patch("playwright.sync_api.sync_playwright")
    def test_http_403_stops_all_remaining_searches(self, playwright, sleep, allowed):
        previous = [{"id": "depop|old", "source": "Depop"}]
        response = mock.Mock(status=403)
        page = mock.Mock()
        page.goto.return_value = response
        page.title.return_value = "Forbidden - Depop"
        browser = mock.Mock()
        browser.new_page.return_value = page
        playwright.return_value.__enter__.return_value.chromium.launch.return_value = browser
        config = {"enabled": True, "test_mode": True, "robots_txt_exception": True,
                  "queries": ["first", "second", "third"], "limits": {
                      "requests_per_minute": 6, "requests_per_hour": 180,
                      "requests_per_day": 1000, "minimum_delay_seconds": 10,
                      "max_searches_per_run": 3, "max_pages_per_search": 1,
                      "retry_delay_seconds": 60, "max_retries_per_request": 1}}
        listings, status = depop.collect(config, previous, "now")
        self.assertEqual(status["status"], "blocked")
        self.assertEqual(page.goto.call_count, 1)
        self.assertEqual([x["id"] for x in listings], ["depop|old"])
        self.assertFalse(listings[0]["active"])

    def test_disabled_source_preserves_previous(self):
        previous = [{"id": "depop|old", "source": "Depop"}]
        listings, status = depop.collect({"enabled": False}, previous, "now")
        self.assertEqual([x["id"] for x in listings], [x["id"] for x in previous])
        self.assertFalse(listings[0]["active"])
        self.assertEqual(status["status"], "off")

    def test_invalid_config_preserves_previous(self):
        previous = [{"id": "depop|old", "source": "Depop"}]
        listings, status = depop.collect(
            {"enabled": True, "queries": "not-a-list"}, previous, "now"
        )
        self.assertEqual([x["id"] for x in listings], [x["id"] for x in previous])
        self.assertFalse(listings[0]["active"])
        self.assertEqual(status["status"], "error")

    def test_explicit_robots_exception_is_required_and_scoped_to_depop(self):
        with mock.patch("connectors.allowed", return_value=False):
            self.assertTrue(depop._robots_allowed({"robots_txt_exception": True}))
            self.assertFalse(depop._robots_allowed({}))

    def test_robots_refusal_preserves_previous_without_launching_browser(self):
        previous = [{"id": "depop|old", "source": "Depop"}]
        with mock.patch("connectors.allowed", return_value=False):
            listings, status = depop.collect(
                {"enabled": True, "queries": ["vintage jacket"], "max_scrolls": 0},
                previous, "now"
            )
        self.assertEqual([x["id"] for x in listings], [x["id"] for x in previous])
        self.assertFalse(listings[0]["active"])
        self.assertEqual(status["status"], "blocked")
        self.assertIn("robots.txt", status["message"])


if __name__ == "__main__":
    unittest.main()
