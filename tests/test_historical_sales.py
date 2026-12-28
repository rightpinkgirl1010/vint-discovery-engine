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
        self.assertIn("un-pinned historical discovery", thurmont["description"])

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

    @mock.patch.object(historical_sales.time, "sleep")
    @mock.patch.object(historical_sales.requests, "get")
    def test_wayback_retries_temporary_503(self, get, sleep):
        unavailable = mock.Mock(status_code=503, text="temporary")
        recovered = mock.Mock(status_code=200)
        recovered.json.return_value = [["timestamp", "original"], ["20240101", "https://www.estatesales.net/MD/Frederick/123"]]
        recovered.raise_for_status.return_value = None
        get.side_effect = [unavailable, recovered]
        rows = historical_sales._wayback_urls("https://www.estatesales.net/MD/Frederick")
        self.assertEqual(len(rows), 1)
        self.assertEqual(get.call_count, 2)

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
