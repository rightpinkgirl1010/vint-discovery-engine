import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from pick_snapshot import pick
from shop_all import carry_match_results


class ReviewFixTests(unittest.TestCase):
    def test_match_results_survive_only_when_the_listing_photo_is_unchanged(self):
        old = [
            {"id": "same", "image": "one.jpg", "pinKey": "pins-v1", "pinMatches": []},
            {"id": "changed", "image": "old.jpg", "pinKey": "pins-v1"},
        ]
        fresh = [
            {"id": "same", "image": "one.jpg"},
            {"id": "changed", "image": "new.jpg"},
        ]
        carry_match_results(fresh, old)
        self.assertEqual(fresh[0]["pinKey"], "pins-v1")
        self.assertEqual(fresh[0]["pinMatches"], [])
        self.assertNotIn("pinKey", fresh[1])

    def test_newer_committed_matching_snapshot_wins_without_dropping_cached_sales(self):
        def snapshot(checked, sales):
            return {
                "updated": checked,
                "listings": [{"id": checked}],
                "sales": sales,
                "shop_all": {"pinterest_matching": {"checked": checked}},
            }

        with tempfile.TemporaryDirectory() as folder:
            committed = pathlib.Path(folder, "committed.json")
            cached = pathlib.Path(folder, "cached.json")
            committed.write_text(json.dumps(snapshot("2026-12-02", [])), encoding="utf-8")
            cached.write_text(json.dumps(snapshot("2026-12-01", ["sale"])), encoding="utf-8")
            self.assertTrue(pick(committed, cached))
            selected = json.loads(cached.read_text(encoding="utf-8"))
            self.assertEqual(selected["listings"][0]["id"], "2026-12-02")
            self.assertEqual(selected["sales"], ["sale"])
            self.assertFalse(pick(committed, cached))

    def test_matching_progress_timestamp_beats_an_unrelated_newer_cache_timestamp(self):
        committed_data = {
            "updated": "2026-12-02",
            "listings": [{"id": "matched"}],
            "sales": [],
            "shop_all": {"pinterest_matching": {"checked": "2026-12-02"}},
        }
        cached_data = {
            "updated": "2026-12-03",
            "listings": [{"id": "unmatched"}],
            "sales": ["sale"],
        }
        with tempfile.TemporaryDirectory() as folder:
            committed = pathlib.Path(folder, "committed.json")
            cached = pathlib.Path(folder, "cached.json")
            committed.write_text(json.dumps(committed_data), encoding="utf-8")
            cached.write_text(json.dumps(cached_data), encoding="utf-8")
            self.assertTrue(pick(committed, cached))
            selected = json.loads(cached.read_text(encoding="utf-8"))
            self.assertEqual(selected["listings"], [{"id": "matched"}])
            self.assertEqual(selected["sales"], ["sale"])

    def test_equal_matching_timestamps_keep_cached_snapshot(self):
        with tempfile.TemporaryDirectory() as folder:
            committed = pathlib.Path(folder, "committed.json")
            cached = pathlib.Path(folder, "cached.json")
            committed.write_text(json.dumps({
                "updated": "2026-12-02",
                "listings": [{"id": "committed"}],
                "shop_all": {"pinterest_matching": {"checked": "2026-12-02"}},
            }), encoding="utf-8")
            cached.write_text(json.dumps({
                "updated": "2026-12-03",
                "listings": [{"id": "cached"}],
                "shop_all": {"pinterest_matching": {"checked": "2026-12-02"}},
            }), encoding="utf-8")
            self.assertFalse(pick(committed, cached))
            self.assertEqual(
                json.loads(cached.read_text(encoding="utf-8"))["listings"],
                [{"id": "cached"}],
            )

    def test_non_object_snapshots_are_ignored(self):
        with tempfile.TemporaryDirectory() as folder:
            committed = pathlib.Path(folder, "committed.json")
            cached = pathlib.Path(folder, "cached.json")
            committed.write_text("[]", encoding="utf-8")
            cached.write_text(json.dumps({"listings": [{"id": "cached"}]}), encoding="utf-8")
            self.assertFalse(pick(committed, cached))


if __name__ == "__main__":
    unittest.main()
