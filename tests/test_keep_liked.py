import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from connectors import keep_liked


class KeepLikedTests(unittest.TestCase):
    def test_liked_sold_listing_is_kept_as_sold(self):
        sold = [{"id": "a", "availability_status": "unavailable"}, {"id": "b", "availability_status": "sold"}]
        kept = keep_liked([], sold, [], {"a"})
        self.assertEqual([(r["id"], r["availability_status"], r["active"]) for r in kept],
                         [("a", "unavailable", False)])

    def test_liked_listing_dropped_from_its_feed_is_kept(self):
        kept = keep_liked([], [], [{"id": "a", "active": True, "availability_status": "active"}], {"a"})
        self.assertEqual(kept[0]["availability_status"], "unverified")

    def test_sold_status_is_remembered(self):
        kept = keep_liked([], [], [{"id": "a", "availability_status": "sold"}], {"a"})
        self.assertEqual(kept[0]["availability_status"], "sold")

    def test_listed_rows_are_not_duplicated(self):
        rows = [{"id": "a"}]
        self.assertEqual(len(keep_liked(rows, rows, rows, {"a"})), 1)


if __name__ == "__main__":
    unittest.main()
