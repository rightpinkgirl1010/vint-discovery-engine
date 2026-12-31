"""Offline unit tests for shopgoodwill_collector.py."""

import io
import json
import unittest
from urllib import error as urllib_error

import shopgoodwill_collector as sgw


class _FakeResponse:
    def __init__(self, body: bytes, status: int = 200) -> None:
        self._body = body
        self.status = status

    def read(self, amt: int = -1) -> bytes:
        return self._body if amt < 0 else self._body[:amt]

    def getcode(self) -> int:
        return self.status

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def _http_error(code: int, body: bytes = b"") -> urllib_error.HTTPError:
    return urllib_error.HTTPError(
        url=sgw.BUYER_API_SEARCH_URL,
        code=code,
        msg=f"HTTP {code}",
        hdrs={},
        fp=io.BytesIO(body),
    )


class ShopGoodwillCollectorTests(unittest.TestCase):
    def test_search_link_fallback_builds_and_dedupes_urls(self) -> None:
        links = sgw.search_link_fallback(
            ["vintage brass lamp", "  Vintage   Brass Lamp  ", "", "sterling ring"]
        )
        self.assertEqual(len(links), 2)
        self.assertEqual(links[0]["query"], "vintage brass lamp")
        self.assertEqual(
            links[0]["url"],
            f"{sgw.SHOPGOODWILL_BASE_URL}{sgw.SHOPGOODWILL_SEARCH_PATH}?st=vintage+brass+lamp",
        )
        self.assertFalse(links[0]["robots_crawling_allowed"])
        self.assertEqual(links[0]["crawl_delay_seconds"], 120)
        self.assertEqual(links[1]["query"], "sterling ring")
        self.assertEqual(
            links[1]["url"],
            f"{sgw.SHOPGOODWILL_BASE_URL}{sgw.SHOPGOODWILL_SEARCH_PATH}?st=sterling+ring",
        )

    def test_collect_search_terms_defaults_to_fallback_without_network(self) -> None:
        called = False

        def fail_urlopen(*args, **kwargs):
            nonlocal called
            called = True
            raise AssertionError("Network must not be called in fallback mode")

        collector = sgw.ShopGoodwillCollector(urlopen_fn=fail_urlopen)
        result = collector.collect_search_terms(["vintage lamp", "ceramic vase"])
        self.assertFalse(called)
        self.assertEqual(result.status, "fallback")
        self.assertEqual(result.attempts, 0)
        self.assertEqual(len(result.fallback_links), 2)

    def test_fetch_listings_200_parses_and_normalizes_json(self) -> None:
        payload = {
            "searchResults": {
                "items": [
                    {
                        "itemId": 123456,
                        "title": "Vintage  Brass   Table Lamp",
                        "currentPrice": 24.5,
                        "shippingPrice": 11.25,
                        "imageURL": "img-123456.jpg",
                        "sellerId": 42,
                        "sellerName": "Goodwill Industries of Example",
                        "endTime": "2026-12-31T20:00:00",
                    },
                    {
                        "itemId": 123456,
                        "title": "Duplicate item should be dropped",
                        "currentPrice": 24.5,
                    },
                    {
                        "invalid": True,
                    },
                ]
            }
        }
        calls = []

        def fake_urlopen(req, timeout=15.0):
            calls.append(req)
            return _FakeResponse(json.dumps(payload).encode("utf-8"), status=200)

        collector = sgw.ShopGoodwillCollector(urlopen_fn=fake_urlopen)
        result = collector.fetch_listings("vintage lamp")
        self.assertEqual(len(calls), 1)
        self.assertEqual(result.status, "ok")
        self.assertEqual(result.http_status, 200)
        self.assertEqual(result.count, 1)
        item = result.listings[0]
        self.assertEqual(item["title"], "Vintage Brass Table Lamp")
        self.assertEqual(item["price"], 24.5)
        self.assertEqual(item["shipping_price"], 11.25)
        self.assertEqual(item["url"], f"{sgw.SHOPGOODWILL_ITEM_URL_PREFIX}123456")
        self.assertEqual(item["source"], "ShopGoodwill")
        self.assertEqual(item["shop_name"], "Goodwill Industries of Example")
        self.assertEqual(item["search_queries"], ["vintage lamp"])
        self.assertEqual(len(result.fallback_links), 1)

    def test_fetch_listings_stops_cleanly_on_401_403_423(self) -> None:
        cases = (
            (401, "unauthorized"),
            (403, "blocked"),
            (423, "blocked"),
        )
        for code, expected_status in cases:
            with self.subTest(code=code):
                call_count = 0

                def fake_urlopen(req, timeout=15.0, _code=code):
                    nonlocal call_count
                    call_count += 1
                    raise _http_error(_code)

                collector = sgw.ShopGoodwillCollector(urlopen_fn=fake_urlopen)
                result = collector.collect_search_terms(
                    ["term one", "term two", "term three"],
                    live_fetch=True,
                )
                self.assertEqual(call_count, 1)
                self.assertEqual(result.attempts, 1)
                self.assertEqual(result.http_status, code)
                self.assertEqual(result.status, expected_status)
                self.assertEqual(result.error, f"http_{code}")
                self.assertEqual(len(result.fallback_links), 3)

    def test_fetch_listings_handles_405_cleanly(self) -> None:
        def fake_urlopen(req, timeout=15.0):
            raise _http_error(405)

        collector = sgw.ShopGoodwillCollector(urlopen_fn=fake_urlopen)
        result = collector.fetch_listings("vintage lamp")
        self.assertEqual(result.status, "method_not_allowed")
        self.assertEqual(result.http_status, 405)
        self.assertEqual(result.attempts, 1)
        self.assertEqual(result.error, "http_405")
        self.assertEqual(len(result.fallback_links), 1)

    def test_safe_json_loads_guards_invalid_and_oversized_payloads(self) -> None:
        data, err = sgw.safe_json_loads(b"")
        self.assertIsNone(data)
        self.assertEqual(err, "empty_response")

        data, err = sgw.safe_json_loads(b"{bad json")
        self.assertIsNone(data)
        self.assertTrue(err.startswith("invalid_json:"))

        data, err = sgw.safe_json_loads(b"x" * 20, max_bytes=10)
        self.assertIsNone(data)
        self.assertEqual(err, "response_too_large:20")


if __name__ == "__main__":
    unittest.main()
