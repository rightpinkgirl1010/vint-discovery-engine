import pathlib
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import connectors


class AuditFixTests(unittest.TestCase):
    def test_shipping_answers_are_reused_between_runs(self):
        with tempfile.TemporaryDirectory() as folder:
            policy = {"shipping_cache_path": str(pathlib.Path(folder, "cache.json"))}
            with mock.patch("connectors.check_listing_availability", return_value=("active", "test")), \
                    mock.patch("connectors.check_us_shipping", return_value="ships_to_us") as check:
                for _ in range(2):
                    kept, _counts = connectors.apply_listing_policy([{"url": "https://s.example/p/1"}], policy)
                    self.assertEqual(len(kept), 1)
            self.assertEqual(check.call_count, 1)

    def test_excluded_listings_are_not_status_checked(self):
        with mock.patch("connectors.check_listing_availability") as status, \
                mock.patch("connectors.check_us_shipping", return_value="unknown"):
            connectors.apply_listing_policy([{"url": "https://s.example/p/2"}])
        status.assert_not_called()

    def test_robots_is_fetched_once_per_site(self):
        reply = mock.Mock(status_code=200, text="User-agent: *\nDisallow: /private")
        with mock.patch("connectors.requests.get", return_value=reply) as get:
            self.assertTrue(connectors.allowed("https://robots.example/a"))
            self.assertFalse(connectors.allowed("https://robots.example/private/b"))
        self.assertEqual(get.call_count, 1)


if __name__ == "__main__":
    unittest.main()
