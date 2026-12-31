import json
import pathlib
import re
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]


class VerifiedLocalSaleSeedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        payload = json.loads((ROOT / "data/verified_local_sale_seeds.json").read_text(encoding="utf-8"))
        cls.events = payload["events"]

    def test_verified_seed_records_have_explicit_dates_addresses_and_sources(self):
        self.assertGreaterEqual(len(self.events), 15)
        self.assertEqual(len({row["id"] for row in self.events}), len(self.events))
        for row in self.events:
            with self.subTest(event=row["id"]):
                self.assertEqual(row["event_type"], "public_sale")
                self.assertRegex(row["event_date"], r"^\\d{4}-\\d{2}-\\d{2}$")
                self.assertRegex(row["start_date"], r"^\\d{4}-\\d{2}-\\d{2}$")
                self.assertRegex(row["end_date"], r"^\\d{4}-\\d{2}-\\d{2}$")
                self.assertTrue(row["address"])
                self.assertTrue(row["city"])
                self.assertTrue(row["state"])
                self.assertTrue(row["source"])
                self.assertTrue(row["source_url"].startswith("https://"))
                self.assertTrue(row["date_evidence"])
                self.assertIn("explicit", row["historical_confidence"])

    def test_past_year_and_upcoming_events_are_both_present(self):
        as_of = "2026-12-31"
        past = [row for row in self.events if row["event_date"] < as_of]
        current_or_upcoming = [row for row in self.events if row["event_date"] >= as_of]
        self.assertGreaterEqual(len(past), 8)
        self.assertGreaterEqual(len(current_or_upcoming), 8)
        self.assertTrue(all(row["historical"] and row["status"] == "completed" for row in past))
        self.assertTrue(all(not row["historical"] and row["status"] == "scheduled" for row in current_or_upcoming))

    def test_collector_preserves_curated_sale_seeds_in_historical_cache(self):
        source = (ROOT / "collector.py").read_text(encoding="utf-8")
        self.assertIn('("data/newspaper_sales_seed.json", "data/verified_local_sale_seeds.json")', source)
        self.assertIn('archive_by_id.update({x.get("id"): x for x in seed_archive.get("events", []) if x.get("id")})', source)

    def test_seed_descriptions_do_not_store_phone_or_email_contact_details(self):
        contact = re.compile(r"(?:\\+?1[ .-]?)?(?:\\(?\\d{3}\\)?[ .-]?)\\d{3}[ .-]\\d{4}|[A-Z0-9._%+-]+@[A-Z0-9.-]+\\.[A-Z]{2,}", re.I)
        for row in self.events:
            with self.subTest(event=row["id"]):
                self.assertIsNone(contact.search(row["description"]))


if __name__ == "__main__":
    unittest.main()
