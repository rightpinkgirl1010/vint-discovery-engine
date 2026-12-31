import pathlib
import sys
import unittest
import tempfile
from datetime import date
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from location import classified_sources as cs
from location import public_sources


class ClassifiedSourceTests(unittest.TestCase):
    def test_five_publishers_have_four_date_aware_search_rounds(self):
        rows = [cs.build_search_rounds(source, today=date(2026, 12, 31)) for source in cs.SOURCES]
        self.assertEqual(len(rows), 5)
        self.assertEqual(sum(len(rounds) for rounds in rows), 20)
        catoctin = next(source for source in cs.SOURCES if source["id"] == "catoctin-banner")
        self.assertTrue(catoctin["archive_url"].endswith("/2026-back-issues/"))
        upcoming = rows[0][0]["query"]
        past = rows[0][1]["query"]
        self.assertIn("after:2026-12-31", upcoming)
        self.assertIn("before:2027-03-31", upcoming)
        self.assertIn("February 2027", upcoming)
        self.assertIn("after:2025-12-31", past)
        self.assertIn("before:2027-01-01", past)
        self.assertTrue(all(item["url"].startswith("https://www.google.com/search?q=") for group in rows for item in group))

    def test_parser_extracts_sale_relevant_categories_and_removes_contact_details(self):
        page = """
        <html><body>
          <h2>Classifieds - HoCoMo</h2>
          <script>var fake = "FURNITURE";</script>
          <h3>ANTIQUES - SEE COLLECTIBLES CATEGORY ALSO!</h3>
          <ul><li>Antique oak sideboard, excellent condition, $225, call 443-555-0198 or email seller@example.com.</li></ul>
          <h3>MOVING, GARAGE &amp; YARD SALES</h3>
          <p>Moving sale Saturday with furniture, lamps, vintage clothes and kitchen items.</p>
          <h3>FURNITURE - SEE HOUSEHOLD CATEGORY ALSO!</h3>
          <p>Vintage oak dresser with original brass pulls, excellent condition, $140.</p>
          <h3>FARM &amp; GARDEN - Prepayment Notice! Hay and straw rules apply.</h3>
          <p>Antique garden bench and vintage cast iron planter, $60.</p>
          <h3>FOR SALE</h3><p>Vintage rifle and ammunition collection, contact seller for details.</p>
          <h3>HELP WANTED</h3><p>Hiring servers at a local restaurant with flexible shifts.</p>
        </body></html>
        """
        rows = cs.parse_classified_page(page, cs.SOURCES[3], cs.SOURCES[3]["url"], "2026-12-31T00:00:00Z")
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0]["category"], "Antiques")
        self.assertEqual(rows[1]["category"], "Moving, garage & yard sales")
        self.assertEqual(rows[2]["category"], "Furniture")
        self.assertEqual(rows[3]["category"], "Farm & garden")
        self.assertNotIn("443-555-0198", rows[0]["description"])
        self.assertNotIn("seller@example.com", rows[0]["description"])
        self.assertIsNone(rows[0]["sale_date"])
        self.assertFalse(rows[0]["map_eligible"])
        self.assertEqual(rows[0]["event_type"], "classified_lead")

    def test_duplicate_ads_are_deduplicated(self):
        page = """
        <h3>FURNITURE</h3>
        <li>Vintage teak coffee table, excellent condition, $80.</li>
        <li>Vintage teak coffee table, excellent condition, $80.</li>
        """
        rows = cs.parse_classified_page(page, cs.SOURCES[3], cs.SOURCES[3]["url"])
        self.assertEqual(len(rows), 1)

    def test_poll_returns_manual_searches_even_when_publishers_cannot_be_polled(self):
        with patch.object(cs, "_fetch_html", side_effect=PermissionError("robots denied")), patch.object(cs.time, "sleep"):
            leads, publishers, status = cs.collect_classified_sources(today=date(2026, 12, 31))
        self.assertEqual(len(publishers), 5)
        self.assertEqual(status["search_count"], 20)
        self.assertEqual(len(leads), 0)
        self.assertTrue(all(len(item["search_rounds"]) == 4 for item in publishers))
        self.assertTrue(all(item["poll_status"] == "blocked_or_unavailable" for item in publishers if item["poll_url"]))
        self.assertTrue(all(item["poll_status"] == "search_links_only" for item in publishers if not item["poll_url"]))

    def test_public_snapshot_contains_separate_classified_leads_and_source_status(self):
        sample_lead = {"id": "classified:test:1", "event_type": "classified_lead", "map_eligible": False}
        sample_source = {"id": "test", "search_rounds": [{}, {}, {}, {}]}
        sample_status = {"name": "Classifieds", "status": "ok", "count": 1, "search_count": 20, "message": "ok", "checked": "2026-12-31T00:00:00Z"}
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(public_sources, "OUT", Path(directory) / "public_sources.json"), \
                 patch.object(public_sources, "collect_parcels", return_value=[]), \
                 patch.object(public_sources, "collect_loc", return_value=([], {"name": "LOC", "status": "empty", "count": 0, "message": "none"})), \
                 patch.object(public_sources, "collect_classified_sources", return_value=([sample_lead], [sample_source], sample_status)), \
                 patch.object(public_sources, "collect_weather", return_value={"name": "NWS", "status": "ok", "count": 0, "message": "forecast", "checked": "2026-12-31T00:00:00Z"}):
                result, statuses = public_sources.collect_public_sources()
            self.assertEqual(result["classified_leads"], [sample_lead])
            self.assertEqual(result["classified_publishers"], [sample_source])
            self.assertEqual(result["classified_status"], sample_status)
            self.assertIn(sample_status, statuses)


if __name__ == "__main__":
    unittest.main()
