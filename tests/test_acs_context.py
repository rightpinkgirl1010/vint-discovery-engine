import pathlib, sys, unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from location import acs_context


class ACSRangeContextTests(unittest.TestCase):
    @mock.patch.object(acs_context.requests, "get")
    def test_returns_housing_ranges_without_resident_age(self, get):
        class Response:
            def raise_for_status(self):
                pass
            def json(self):
                headers = ["NAME", *[f"B25034_{n:03d}{s}" for n in range(1, 12) for s in ("E", "M")],
                           *[f"B19001_{n:03d}{s}" for n in range(1, 18) for s in ("E", "M")],
                           *[f"B25075_{n:03d}{s}" for n in range(1, 28) for s in ("E", "M")]]
                return [headers, ["Test block group", *["100"] * (len(headers) - 1)]]

        get.return_value = Response()
        result = acs_context.fetch_block_group_context(
            {"state": "24", "county": "021", "tract": "000100", "block_group": "1", "geoid": "240210001001"},
            api_key="test-key",
        )
        self.assertEqual(result["structure_year_built_ranges"]["1939_or_earlier"]["estimate"], 100)
        self.assertEqual(result["household_income_ranges_2024_dollars"]["200000_plus"]["estimate"], 100)
        self.assertEqual(result["owner_occupied_home_value_ranges"]["2000000_plus"]["estimate"], 100)
        self.assertNotIn("householder_age_55_plus_ranges", result)
        self.assertNotIn("median_household_income", result)
        self.assertNotIn("median_year_structure_built", result)
        self.assertNotIn("median_owner_occupied_home_value", result)
        requested = get.call_args.kwargs["params"]["get"].split(",")
        self.assertIn("B25075_027E", requested)
        self.assertIn("B19001_017E", requested)
        self.assertFalse(any(variable.startswith("B25007_") for variable in requested))


if __name__ == "__main__":
    unittest.main()
