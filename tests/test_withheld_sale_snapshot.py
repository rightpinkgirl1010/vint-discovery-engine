import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVENT_ID = "esnet-finksburg-5191590"


class WithheldSaleSnapshotTests(unittest.TestCase):
    def test_withheld_sale_is_null_and_unpinned_in_all_published_snapshots(self):
        for path, collection in (
            ("data/listings.json", "sales"),
            ("data/geocoded_sales.json", "events"),
            ("data/local_sales.json", "events"),
        ):
            with self.subTest(path=path):
                payload = json.loads((ROOT / path).read_text(encoding="utf-8"))
                event = next(row for row in payload[collection] if row.get("id") == EVENT_ID)
                self.assertIsNone(event.get("address"))
                self.assertIsNone(event.get("latitude"))
                self.assertIsNone(event.get("longitude"))
                self.assertTrue(event.get("address_withheld"))
                self.assertEqual(event.get("geocode_status"), "location_not_specific")
                self.assertIsNone(event.get("within_search_radius"))
                self.assertEqual(event.get("address_release_at"), "2027-01-01T09:00:00-05:00")
                self.assertEqual(event.get("source_url") or event.get("url"),
                                 "https://frontdoor.estatesales.net/MD/Finksburg/21048/5191590")

    def test_etsy_is_off_but_public_bad_moon_feed_is_preserved(self):
        payload = json.loads((ROOT / "sources.json").read_text(encoding="utf-8"))
        self.assertFalse(payload["etsy"]["enabled"])
        self.assertFalse(payload["etsy"]["anti_bot_bypass"])
        bad_moon = next(row for row in payload["feeds"] if row["name"] == "Bad Moon Vintage")
        self.assertTrue(bad_moon["enabled"])
        self.assertTrue(bad_moon["url"].endswith("/collections/all.atom"))


if __name__ == "__main__":
    unittest.main()
