import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
EVENT_ID = "esnet-finksburg-5191590"
RELEASE_AT = "2027-01-01T09:00:00-05:00"
SOURCE_URL = "https://frontdoor.estatesales.net/MD/Finksburg/21048/5191590"


class WithheldSaleSnapshotTests(unittest.TestCase):
    def read_event(self, relative_path, collection):
        payload = json.loads((ROOT / relative_path).read_text(encoding="utf-8"))
        rows = payload[collection]
        return next(row for row in rows if row.get("id") == EVENT_ID)

    def test_withheld_sale_is_preserved_without_address_or_map_coordinates(self):
        for path, collection in (
            ("data/listings.json", "sales"),
            ("data/geocoded_sales.json", "events"),
            ("data/local_sales.json", "events"),
        ):
            with self.subTest(path=path):
                event = self.read_event(path, collection)
                self.assertIsNone(event.get("address"))
                self.assertTrue(event.get("address_withheld"))
                self.assertIsNone(event.get("latitude"))
                self.assertIsNone(event.get("longitude"))
                self.assertEqual(event.get("geocode_status"), "location_not_specific")
                self.assertIsNone(event.get("within_search_radius"))
                self.assertEqual(event.get("city"), "Finksburg")
                self.assertEqual(event.get("state"), "MD")
                self.assertEqual(event.get("zip"), "21048")
                self.assertEqual(event.get("event_date"), "2027-01-02T09:00:00-05:00")
                self.assertEqual(event.get("start_date"), "2027-01-02T09:00:00-05:00")
                self.assertEqual(event.get("end_date"), "2027-01-03T14:00:00-05:00")
                self.assertEqual(event.get("address_release_at"), RELEASE_AT)
                self.assertEqual(event.get("source_url") or event.get("url"), SOURCE_URL)

    def test_source_catalog_keeps_etsy_disabled_pending_authorization(self):
        payload = json.loads((ROOT / "sources.json").read_text(encoding="utf-8"))
        self.assertFalse(payload["etsy"]["enabled"])
        self.assertFalse(payload["etsy"]["anti_bot_bypass"])


if __name__ == "__main__":
    unittest.main()
