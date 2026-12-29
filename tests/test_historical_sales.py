import datetime as dt
import pathlib
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import historical_sales


class HistoricalSalesTests(unittest.TestCase):
    def test_curated_newspaper_seed_records_have_dates_and_provenance(self):
        seed_path = pathlib.Path(__file__).resolve().parent.parent / "data" / "newspaper_sales_seed.json"
        import json
        rows = json.loads(seed_path.read_text(encoding="utf-8"))["events"]
        self.assertGreaterEqual(len(rows), 8)
        for row in rows:
            self.assertTrue(row.get("historical"))
            self.assertRegex(row.get("event_date", ""), r"^\d{4}-\d{2}-\d{2}$")
            self.assertTrue(row.get("source_issue_date"))
            self.assertTrue(row.get("url", "").startswith("https://newspaperarchive.com/"))
            self.assertTrue(row.get("date_evidence"))
        thurmont = next(x for x in rows if x["id"].endswith("1980-06-21-thurmont-yard-sale"))
        self.assertNotRegex(thurmont.get("address", ""), r"^\d+ ")
        self.assertIn("unpinned historical discovery", thurmont["description"])

    def test_sale_dates_require_explicit_labeled_dates(self):
        self.assertEqual(
            historical_sales._event_dates("Estate Sale. Sale Dates: December 28, 2026 - December 29, 2026"),
            ("2026-12-28", "2026-12-29"),
        )

    def test_archive_capture_date_is_not_used_as_sale_date(self):
        row = historical_sales._extract(
            "https://www.estatesales.net/MD/Frederick/123",
            "<html><title>Estate Sale</title><body>Estate sale in Frederick. Captured 2024-01-01.</body></html>",
            "Internet Archive Wayback Machine", "20240101",
        )
        self.assertIsNone(row)

    def test_explicitly_dated_sale_is_labeled_historical(self):
        row = historical_sales._extract(
            "https://www.estatesales.net/MD/Frederick/123",
            "<html><title>Estate Sale in Frederick</title><body>Sale Dates: December 28, 2026 - December 29, 2026. 123 Main Street.</body></html>",
            "Internet Archive Wayback Machine", "20261201",
        )
        self.assertEqual(row["event_date"], "2026-12-28")
        self.assertEqual(row["end_date"], "2026-12-29")
        self.assertTrue(row["historical"])
        self.assertEqual(row["archive_capture"], "20261201")
        self.assertIn("web.archive.org", row["archive_url"])

    def test_archived_regional_listing_uses_its_url_location_not_frederick_default(self):
        body = (
            "<html><title>Baltimore estate sale</title><body>"
            "Sale Dates: December 28, 2026 - December 29, 2026. "
            "123 Main Street.</body></html>"
        )
        cases = (
            ("https://www.estatesales.net/MD/Baltimore/21224/12345", "Baltimore", "MD", "21224"),
            ("https://www.estatesales.net/MD/Silver-Spring/20910/12345", "Silver Spring", "MD", "20910"),
            ("https://www.estatesales.net/DC/Washington/20008/12345", "Washington", "DC", "20008"),
            ("https://www.estatesales.net/VA/Alexandria/22312/12345", "Alexandria", "VA", "22312"),
        )
        for url, city, state, zipcode in cases:
            with self.subTest(url=url):
                row = historical_sales._extract(
                    url, body, "Internet Archive Wayback Machine", "20261201"
                )
                self.assertEqual((row["city"], row["state"], row["zip"]), (city, state, zipcode))

    def test_archive_search_seeds_cover_the_baltimore_dc_corridor(self):
        seeds = set(historical_sales.SEEDS)
        for location in (
            "MD/Baltimore", "MD/Columbia", "MD/Annapolis", "MD/Gaithersburg",
            "MD/Hagerstown", "MD/Rockville", "MD/Silver-Spring", "MD/Westminster",
            "DC/Washington", "VA/Alexandria", "VA/Arlington", "VA/Leesburg",
        ):
            with self.subTest(location=location):
                self.assertTrue(any(location in seed for seed in seeds))
        self.assertEqual(historical_sales.MAX_PAGES, 3)

    def test_yard_sale_search_urls_supply_their_locality(self):
        self.assertEqual(
            historical_sales._location_from_url(
                "https://www.yardsalesearch.com/yard-sales-md-frederick.html"
            ),
            ("Frederick", "MD", ""),
        )
        body = (
            "<html><title>Yard Sale</title><body>"
            "Sale Date: December 28, 2026. 123 Main Street.</body></html>"
        )
        row = historical_sales._extract(
            "https://www.yardsalesearch.com/listing/12345",
            body,
            "Internet Archive Wayback Machine",
            "20261201",
            seed_url="https://www.yardsalesearch.com/yard-sales-md-frederick.html",
        )
        self.assertEqual((row["city"], row["state"]), ("Frederick", "MD"))

    def test_map_search_expands_across_local_classifieds_and_radius(self):
        root = pathlib.Path(__file__).resolve().parent.parent
        page = (root / "map.html").read_text(encoding="utf-8")
        self.assertRegex(page, r'(?is)<option\b(?=[^>]*\bvalue\s*=\s*["\x27]75["\x27])(?=[^>]*\bselected\b)[^>]*>[^<]*75\s+miles[^<]*</option>')
        self.assertIn('<option value="100">100 miles</option>', page)
        for host in ("baltimore.craigslist.org", "washingtondc.craigslist.org",
                     "frederick.craigslist.org", "hagerstown.craigslist.org"):
            with self.subTest(host=host):
                self.assertIn(host, page)
        self.assertIn("www.auctionzip.com/MD.html", page)
        self.assertNotIn("within_search_radius!==false", page)

    @mock.patch.object(historical_sales.requests, "get")
    def test_wayback_retries_temporary_503_with_bounded_attempts(self, get):
        get.side_effect = historical_sales.requests.HTTPError("503 Service Unavailable")
        with self.assertRaisesRegex(RuntimeError, r"3 attempts \(15s timeout each\)"):
            historical_sales._wayback_urls("https://www.estatesales.net/MD/Frederick")
        self.assertEqual(get.call_count, historical_sales.MAX_RETRIES + 1)

    @mock.patch.object(historical_sales.requests, "get")
    def test_wayback_cdx_uses_original_url_column(self, get):
        response = mock.Mock()
        response.json.return_value = [["timestamp", "original"], ["20240101", "https://www.estatesales.net/MD/Frederick/123"]]
        response.raise_for_status.return_value = None
        get.return_value = response
        rows = historical_sales._wayback_urls("https://www.estatesales.net/MD/Frederick")
        self.assertEqual(rows, [("20240101", "https://www.estatesales.net/MD/Frederick/123")])


if __name__ == "__main__":
    unittest.main()
