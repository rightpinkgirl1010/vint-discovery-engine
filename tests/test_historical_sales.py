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
        self.assertEqual(historical_sales.MAX_PAGES, 4)
        self.assertEqual(historical_sales.MAX_SEEDS_PER_RUN, 8)

    def test_seed_batch_rotates_in_bounded_deterministic_batches(self):
        urls = tuple(f"https://example.test/seed-{i}" for i in range(historical_sales.MAX_SEEDS_PER_RUN * 2))
        first = historical_sales.select_seed_batch(urls, "2026-12-29T00:00:00Z")
        second = historical_sales.select_seed_batch(urls, "2026-12-29T01:00:00Z")
        self.assertEqual(len(first), historical_sales.MAX_SEEDS_PER_RUN)
        self.assertEqual(len(second), historical_sales.MAX_SEEDS_PER_RUN)
        self.assertEqual(len(set(first)), len(first))
        self.assertEqual(len(set(second)), len(second))
        self.assertTrue(set(first).isdisjoint(second))
        self.assertEqual(set(first) | set(second), set(urls))
        self.assertEqual(
            first, historical_sales.select_seed_batch(urls, "2026-12-29T00:00:00Z")
        )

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
        with self.assertRaisesRegex(RuntimeError, r"3 attempts \(5s timeout each\)"):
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

    @mock.patch.object(historical_sales.requests, "get")
    def test_wayback_cdx_skips_malformed_rows_and_bad_json(self, get):
        seed = historical_sales.SEEDS[0]
        response = mock.Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = [
            ["timestamp", "original"],
            None,
            "not-a-list",
            {"timestamp": "20240101"},
            ["", seed + "/empty-ts"],
            ["20240102", seed + "/valid"],
        ]
        get.return_value = response
        rows = historical_sales._wayback_urls(seed + "/")
        self.assertEqual(rows, [("20240102", seed + "/valid")])

        response.json.side_effect = ValueError("not json")
        with self.assertRaisesRegex(RuntimeError, "Malformed Wayback CDX JSON"):
            historical_sales._wayback_urls(seed + "/")

    @mock.patch.object(historical_sales.requests, "get")
    def test_commoncrawl_handles_malformed_jsonl_and_rate_limit(self, get):
        import json
        seed = historical_sales.SEEDS[0]
        older_api = seed + "/cc-older"
        newer_api = seed + "/cc-newer"
        this_year = dt.date.today().year
        older_year = this_year - 1
        info_resp = mock.Mock()
        info_resp.raise_for_status.return_value = None
        info_resp.json.return_value = [
            "bad-entry",
            {"id": f"CC-MAIN-{older_year}-10", "cdx-api": older_api},
            {"id": f"CC-MAIN-{this_year}-10", "cdx-api": newer_api},
        ]
        valid_line = json.dumps({
            "timestamp": "20260101",
            "url": seed + "/1",
            "filename": "crawl-data/a.warc.gz",
            "offset": "10",
            "length": "100",
        })
        cdx_ok = mock.Mock(ok=True, status_code=200)
        cdx_ok.text = "\n".join(["null", "[]", valid_line])
        get.side_effect = [info_resp, cdx_ok]
        found = historical_sales._commoncrawl_urls(seed)
        self.assertEqual(len(found), 1)
        self.assertEqual(get.call_args_list[1].args[0], newer_api)

        cdx_429 = mock.Mock(ok=False, status_code=429, text="")
        get.side_effect = [info_resp, cdx_429]
        with self.assertRaisesRegex(RuntimeError, "HTTP 429"):
            historical_sales._commoncrawl_urls(seed)

    @mock.patch.object(historical_sales.requests, "get")
    def test_commoncrawl_page_guards_range_and_truncated_gzip(self, get):
        self.assertEqual(historical_sales._commoncrawl_page("a.warc.gz", 0, 0), "")
        self.assertEqual(historical_sales._commoncrawl_page("a.warc.gz", -1, 100), "")
        get.assert_not_called()

        response = mock.Mock(content=b"\x1f\x8b\x08\x00truncated")
        response.raise_for_status.return_value = None
        get.return_value = response
        page = historical_sales._commoncrawl_page("/crawl-data/a.warc.gz", 10, 50)
        self.assertIsInstance(page, str)
        requested_url = get.call_args.args[0]
        self.assertNotIn("//", requested_url.replace("https://", ""))

    @mock.patch.object(historical_sales, "_all_seeds", return_value=tuple(
        f"https://example.test/archive-{i}" for i in range(18)
    ))
    @mock.patch.object(historical_sales, "_wayback_urls", return_value=[])
    @mock.patch.object(historical_sales, "_commoncrawl_urls", return_value=[])
    def test_collect_processes_only_one_bounded_seed_batch_per_run(
        self, commoncrawl, wayback, all_seeds
    ):
        _events, statuses = historical_sales.collect_historical_sales(
            now="2026-12-29T00:00:00Z"
        )
        self.assertEqual(wayback.call_count, historical_sales.MAX_SEEDS_PER_RUN)
        self.assertEqual(commoncrawl.call_count, historical_sales.MAX_SEEDS_PER_RUN)
        self.assertEqual(len(statuses), historical_sales.MAX_SEEDS_PER_RUN * 2)

    @mock.patch.object(historical_sales, "_all_seeds", return_value=("https://www.estatesales.net/MD/Frederick",))
    @mock.patch.object(historical_sales, "_wayback_urls", return_value=[])
    @mock.patch.object(historical_sales, "_commoncrawl_urls", return_value=[
        ("2024", "https://www.estatesales.net/MD/Frederick/123", "a.warc.gz", 0, 10),
        ("19990101", "https://www.estatesales.net/MD/Frederick/123", "a.warc.gz", 0, 10),
    ])
    @mock.patch.object(historical_sales, "_commoncrawl_page")
    def test_collect_skips_commoncrawl_fetch_when_capture_date_invalid_or_out_of_range(
        self, cc_page, cc_urls, wb_urls, all_seeds
    ):
        events, _statuses = historical_sales.collect_historical_sales(now="2026-12-29T00:00:00Z")
        self.assertEqual(cc_page.call_count, 0)
        self.assertEqual(events, [])

    @mock.patch.object(historical_sales, "_all_seeds", return_value=("https://www.estatesales.net/MD/Frederick",))
    @mock.patch.object(historical_sales, "_wayback_urls", return_value=[
        ("20260101", "https://www.estatesales.net/MD/Frederick/123"),
        ("20260102", "https://www.estatesales.net/MD/Frederick/123"),
    ])
    @mock.patch.object(historical_sales, "_commoncrawl_urls", return_value=[])
    @mock.patch.object(historical_sales, "_get_retry", side_effect=[
        RuntimeError("Archive request skipped after one 5s attempt: 503 Server Error"),
        RuntimeError("Archive request skipped after one 5s attempt: Read timed out"),
    ])
    def test_collect_reports_degraded_if_any_error_was_rate_limit_or_503(
        self, get_retry, cc_urls, wb_urls, all_seeds
    ):
        _events, statuses = historical_sales.collect_historical_sales(now="2026-12-29T00:00:00Z")
        self.assertEqual(statuses[0]["status"], "degraded")

    def test_extract_and_date_handle_non_string_inputs(self):
        self.assertEqual(historical_sales._date(None), "")
        self.assertIsNone(historical_sales._extract(
            "https://www.estatesales.net/MD/Frederick/123",
            None,
            "Common Crawl",
            "20261201",
        ))


if __name__ == "__main__":
    unittest.main()
