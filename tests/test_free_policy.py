import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "resale_live_app"))
import providers


class FreePolicyTests(unittest.TestCase):
    def test_paid_scrapers_are_hard_disabled(self):
        records, statuses = providers.apify_search("vintage Coach bag")
        self.assertEqual(records, [])
        self.assertTrue(all(x["status"] == "disabled_by_zero_cost_policy" for x in statuses))

    def test_paid_facebook_search_api_is_hard_disabled(self):
        records, status = providers.facebook_search("yard sale Frederick")
        self.assertEqual(records, [])
        self.assertEqual(status["status"], "disabled_by_zero_cost_policy")


if __name__ == "__main__":
    unittest.main()
