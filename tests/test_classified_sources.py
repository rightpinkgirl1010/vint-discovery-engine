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
                self.assertIn(row["region_query"], search["query"])
                self.assertTrue(search["url"].startswith("https://www.google.com/search?q="))

    def test_hocomo_parser_keeps_relevant_item_ads_and_removes_contacts(self):
        from location.classified_sources import parse_hocomo_classifieds

        page = """
        <h2>ANTIQUES</h2><ul>
          <li>Antique china set, circa 1905, $250, call 240-876-7849.</li>
          <li>Antique dresser at 12 Oak Street, $40, text 240-111-2222.</li>
          <li>Wanted: old records, seeking collection.</li>
          <li>Vintage Sean John jacket, $25, call 240-111-2222.</li>
          <li>Akademiks jeans, $20, call 240-111-2222.</li>
        </ul>
        <h2>FURNITURE - SEE HOUSEHOLD CATEGORY ALSO!</h2><ul>
          <li>Mid-century teak coffee table, Eldersburg, $50 obo, text 301-606-5036.</li>
        </ul>
        <h2>HUNTING &amp; FISHING</h2><ul>
          <li>Vintage shotgun, $300, call 410-000-0000.</li>
        </ul>
        """
        rows = parse_hocomo_classifieds(page)
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]["category"], "Antiques")
        self.assertIn("[street address omitted]", rows[1]["description"])
        self.assertNotIn("12 Oak Street", rows[1]["description"])
        self.assertEqual(rows[2]["category"], "Furniture")
        self.assertEqual("$250", rows[0]["price_text"])
        self.assertNotIn("240-876-7849", rows[0]["description"])
        self.assertNotIn("301-606-5036", rows[2]["description"])
        self.assertTrue(all(row["verified_active"] is False for row in rows))

    def test_catoctin_parser_only_keeps_for_sale_and_yard_sale_ads(self):
        from location.classified_sources import parse_catoctin_classifieds

        page = """
        <h3>For Sale</h3>
        <p>Vintage Coach leather bag, good condition, $40, call 240-111-2222.</p>
        <h3>Yard Sales</h3>
        <p>Community yard sale in Emmitsburg, Saturday morning, household items.</p>
        <h3>Wanted</h3>
        <p>Wanted: antique dolls and old postcards.</p>
        <h3>Services</h3>
        <p>Home repair and lawn service.</p>
        """
        rows = parse_catoctin_classifieds(page)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["category"], "For Sale")
        self.assertEqual(rows[1]["category"], "Yard Sale")
        self.assertNotIn("240-111-2222", rows[0]["description"])
        self.assertTrue(all(row["verified_active"] is False for row in rows))


if __name__ == "__main__":
    unittest.main()
