import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from location.classified_sources import collect_classified_searches


class ClassifiedSearchTests(unittest.TestCase):
    def test_five_local_publishers_each_have_four_focused_searches(self):
        rows = collect_classified_searches()
        self.assertEqual(len(rows), 5)
        self.assertEqual(sum(len(row["search_rounds"]) for row in rows), 20)
        self.assertEqual(len({row["id"] for row in rows}), 5)
        for row in rows:
            self.assertTrue(row["url"].startswith("https://"))
            self.assertEqual(len(row["search_rounds"]), 4)
            for search in row["search_rounds"]:
                self.assertIn(row["search_domain"], search["query"])
                self.assertTrue(search["url"].startswith("https://www.google.com/search?q="))
                self.assertIn(search["label"], (
                    "Yard & garage sales", "Estate sales & auctions",
                    "Antiques & vintage", "Household goods & rummage",
                ))


if __name__ == "__main__":
    unittest.main()
