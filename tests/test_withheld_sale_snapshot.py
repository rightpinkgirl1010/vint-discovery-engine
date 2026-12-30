import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVENT_ID = "esnet-finksburg-5191590"
RELEASE_AT = "2027-01-01T09:00:00-05:00"
SOURCE_URL = "https://frontdoor.estatesales.net/MD/Finksburg/21048/5191590"


class WithheldSaleSnapshotTests(unittest.TestCase):
    def test_geocoded_and_local_sale_snapshots_do_not_expose_or_pin_withheld_address(self):
        for path, collection in (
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
                self.assertEqual(event.get("address_release_at"), RELEASE_AT)
                self.assertEqual(event.get("source_url") or event.get("url"), SOURCE_URL)
                self.assertEqual(event.get("city"), "Finksburg")
                self.assertEqual(event.get("zip"), "21048")

    def test_raw_listing_snapshot_keeps_only_advertiser_placeholder_not_a_guessed_address(self):
        payload = json.loads((ROOT / "data/listings.json").read_text(encoding="utf-8"))
        event = next(row for row in payload["sales"] if row.get("id") == EVENT_ID)
        # The raw public snapshot preserves the advertiser's notice in its
        # description, but never stores it as a mappable street address.
        self.assertIsNone(event.get("address"))
        self.assertTrue(event.get("address_withheld"))
        self.assertIn("address is withheld", str(event.get("description", "")).casefold())
        self.assertIsNone(event.get("latitude"))
        self.assertIsNone(event.get("longitude"))
        self.assertEqual(event.get("geocode_status"), "location_not_specific")
        self.assertEqual(event.get("location_release_at"), RELEASE_AT)
        self.assertEqual(event.get("url"), SOURCE_URL)

    def test_etsy_uses_zero_key_search_fallback_and_public_bad_moon_feed_is_preserved(self):
        payload = json.loads((ROOT / "sources.json").read_text(encoding="utf-8"))
        self.assertFalse(payload["etsy"]["enabled"])
        self.assertEqual(payload["etsy"]["collection_method"], "search_link_fallback")
        self.assertFalse(payload["etsy"]["requires_commercial_access"])
        self.assertFalse(payload["etsy"]["anti_bot_bypass"])
        self.assertIn("Zero-API-key", payload["etsy"]["authorization_note"])
        bad_moon = next(row for row in payload["feeds"] if row["name"] == "Bad Moon Vintage")
        self.assertTrue(bad_moon["enabled"])
        self.assertTrue(bad_moon["url"].endswith("/collections/all.atom"))


if __name__ == "__main__":
    unittest.main()
