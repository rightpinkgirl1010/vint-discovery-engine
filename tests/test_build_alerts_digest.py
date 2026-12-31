import json
from pathlib import Path
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import build_alerts_digest as digest_builder


class BuildAlertsDigestTests(unittest.TestCase):
    def _write_json(self, path: Path, payload: dict) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload), encoding="utf-8")

    def test_strict_match_gating_and_exclusions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            self._write_json(
                data_dir / "local_sales.json",
                {
                    "updated": "2026-12-28T23:00:00Z",
                    "events": [
                        {
                            "id": "past-event",
                            "title": "Past Sale",
                            "start_date": "2026-12-20T09:00:00-05:00",
                            "end_date": "2026-12-20T14:00:00-05:00",
                            "city": "Towson",
                            "state": "MD",
                            "zip": "21204",
                            "address": "123 Main St",
                        },
                        {
                            "id": "withheld-event",
                            "title": "Upcoming Withheld Sale",
                            "start_date": "2027-01-02T09:00:00-05:00",
                            "end_date": "2027-01-03T14:00:00-05:00",
                            "hours": "9am-2pm",
                            "city": "Finksburg",
                            "state": "MD",
                            "zip": "21048",
                            "address": "SHOULD_BE_STRIPPED",
                            "address_withheld": True,
                            "address_release_at": "2027-01-01T09:00:00-05:00",
                            "location_release_at": "2027-01-01T09:00:00-05:00",
                            "url": "/sale/withheld-event",
                        },
                        {
                            "id": "excluded-event",
                            "title": "Baby Me Pop Up",
                            "start_date": "2027-01-05T09:00:00-05:00",
                            "city": "Baltimore",
                            "state": "MD",
                            "zip": "21201",
                        },
                    ],
                },
            )
            self._write_json(
                data_dir / "listings.json",
                {
                    "updated": "2026-12-30T05:57:53Z",
                    "listings": [
                        {
                            "id": "valid-1",
                            "title": "Vintage Leather Boots",
                            "active": True,
                            "qualified_visual_match": True,
                            "image_reuse_warning": False,
                            "visual_similarity": 0.85,
                            "url": "/item/1",
                        },
                        {
                            "id": "unqualified-1",
                            "title": "High Sim But Unqualified",
                            "active": True,
                            "visual_similarity": 0.92,
                        },
                        {
                            "id": "warned-1",
                            "title": "Reused Image Warning",
                            "active": True,
                            "qualified_visual_match": True,
                            "image_reuse_warning": True,
                            "visual_similarity": 0.95,
                        },
                        {
                            "id": "low-sim-1",
                            "title": "Below Threshold",
                            "active": True,
                            "qualified_visual_match": True,
                            "image_reuse_warning": False,
                            "visual_similarity": 0.79,
                        },
                        {
                            "id": "excluded-1",
                            "title": "Vintage rightpinkgirl1010 shirt",
                            "active": True,
                            "qualified_visual_match": True,
                            "image_reuse_warning": False,
                            "visual_similarity": 0.99,
                        },
                        {
                            "id": "excluded-2",
                            "title": "Normal item",
                            "url": "/feed.rss",
                            "active": True,
                            "qualified_visual_match": True,
                            "image_reuse_warning": False,
                            "visual_similarity": 0.98,
                        },
                    ],
                    "sales": [],
                    "routed_sales": [],
                    "sources": [],
                },
            )
            self._write_json(
                data_dir / "pinterest_manifest.json",
                {
                    "schema_version": 1,
                    "generated_at": "2026-12-30T05:57:51Z",
                    "allowed_rss_url": "rightpinkgirl1010/outfits.rss",
                    "items": [{"id": "a"}],
                    "local_reference_photos": [{"id": "a"}],
                    "rss_pins": [],
                    "summary": {
                        "categories": 1,
                        "local_reference_photos": 1,
                        "rss_pins": 0,
                    },
                },
            )
            self._write_json(
                data_dir / "pinterest_rss_cache.json",
                {
                    "updated": "2026-12-29T07:44:58.230Z",
                    "feeds": [{"id": "rss-outfits", "status": "ok", "fetched": 2, "added": 2}],
                    "items": [
                        {
                            "feedUrl": "rightpinkgirl1010/outfits.rss",
                            "title": "",
                        }
                    ],
                },
            )

            as_of = digest_builder.parse_iso_datetime("2026-12-30T00:00:00Z")
            digest = digest_builder.build_alerts_digest(data_dir=data_dir, as_of=as_of)

            match_ids = [m["id"] for m in digest["high_confidence_matches"]]
            self.assertEqual(match_ids, ["valid-1"])
            self.assertEqual(digest["high_confidence_matches_status"]["count"], 1)
            self.assertEqual(digest["high_confidence_matches_status"]["status"], "ok")

            self.assertEqual(len(digest["upcoming_events"]), 1)
            event = digest["upcoming_events"][0]
            self.assertEqual(event["id"], "withheld-event")
            self.assertIsNone(event["address"])
            self.assertTrue(event["address_withheld"])
            self.assertEqual(event["hours"], "9am-2pm")
            self.assertEqual(event["city"], "Finksburg")
            self.assertEqual(event["state"], "MD")
            self.assertEqual(event["zip"], "21048")
            self.assertEqual(event["address_release_at"], "2027-01-01T09:00:00-05:00")
            self.assertEqual(event["location_release_at"], "2027-01-01T09:00:00-05:00")

            health = digest["sync_health"]
            self.assertTrue(health["local_sales"]["loaded"])
            self.assertTrue(health["listings"]["loaded"])
            self.assertTrue(health["pinterest_local_refs"]["loaded"])
            self.assertTrue(health["pinterest_rss"]["loaded"])
            self.assertTrue(health["pinterest_rss"]["all_feeds_ok"])
            self.assertEqual(health["local_sales"]["updated"], "2026-12-28T23:00:00Z")
            self.assertEqual(health["listings"]["updated"], "2026-12-30T05:57:53Z")
            self.assertEqual(health["pinterest_local_refs"]["local_reference_photos"], 1)
            self.assertEqual(health["pinterest_rss"]["item_count"], 1)

            payload_text = json.dumps(digest).lower()
            for term in ("baby me", "feed.rss", "rightpinkgirl1010"):
                self.assertNotIn(term, payload_text)

    def test_empty_matches_reports_honest_status(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            self._write_json(
                data_dir / "listings.json",
                {
                    "updated": "2026-12-30T05:57:53Z",
                    "listings": [
                        {"id": "x1", "title": "Boots", "active": True, "visual_similarity": 0.91}
                    ],
                },
            )
            digest = digest_builder.build_alerts_digest(data_dir=data_dir)
            self.assertEqual(digest["high_confidence_matches"], [])
            self.assertEqual(digest["high_confidence_matches_status"]["status"], "no_qualified_matches")
            self.assertIn("No qualified visual matches", digest["high_confidence_matches_status"]["note"])
            self.assertFalse(digest["sync_health"]["pinterest_local_refs"]["loaded"])
            self.assertFalse(digest["sync_health"]["pinterest_rss"]["loaded"])


if __name__ == "__main__":
    unittest.main()
