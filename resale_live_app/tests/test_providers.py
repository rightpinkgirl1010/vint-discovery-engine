import unittest

from providers import FOUR, apify_search, facebook_search


class ProviderTests(unittest.TestCase):
    def test_four_contains_expected_marketplaces(self):
        self.assertEqual(FOUR, ("Poshmark", "Mercari", "Depop", "Vinted"))

    def test_apify_search_disabled_by_zero_cost_policy(self):
        listings, statuses = apify_search("vintage jacket")
        self.assertEqual(listings, [])
        self.assertEqual(len(statuses), len(FOUR))
        self.assertEqual([s["platform"] for s in statuses], list(FOUR))
        for status in statuses:
            self.assertEqual(status["status"], "disabled_by_zero_cost_policy")
            self.assertTrue(status.get("message"))

    def test_facebook_search_disabled_by_zero_cost_policy(self):
        listings, status = facebook_search("vintage jacket")
        self.assertEqual(listings, [])
        self.assertEqual(status["platform"], "Facebook")
        self.assertEqual(status["status"], "disabled_by_zero_cost_policy")
        self.assertTrue(status.get("message"))


if __name__ == "__main__":
    unittest.main()
