import pathlib
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from location import acs_context, geocoding


class GeocoderTests(unittest.TestCase):
    @mock.patch.object(geocoding.requests, "get")
    def test_returns_coordinates_and_block_group_geoid(self, get):
        get.return_value.json.return_value = {
            "result": {"addressMatches": [{
                "matchedAddress": "123 MAIN ST, FREDERICK, MD",
                "coordinates": {"x": -77.4, "y": 39.4},
                "geographies": {"Census Blocks": [{
                    "STATE": "24", "COUNTY": "021", "TRACT": "000100",
                    "BLOCK": "1001"
                }]}
            }]}
        }
        result = geocoding.geocode_public_address("123 Main St")
        self.assertEqual(result["geoid"], "240210001001")
        self.assertEqual(result["block_group"], "1")
        self.assertEqual(result["longitude"], -77.4)

    @mock.patch.object(geocoding.requests, "get")
    def test_no_match_returns_none(self, get):
        get.return_value.json.return_value = {"result": {"addressMatches": []}}
        self.assertIsNone(geocoding.geocode_public_address("not an address"))


class ACSContextTests(unittest.TestCase):
    def test_requires_api_key(self):
        with mock.patch.dict("os.environ", {}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "CENSUS_API_KEY"):
                acs_context.fetch_block_group_context({
                    "state": "24", "county": "021", "tract": "000100", "block_group": "1"
                })

    @mock.patch.object(acs_context.requests, "get")
    def test_aggregates_householder_age_and_preserves_moe(self, get):
        headers = acs_context.VARIABLES
        row = {key: "0" for key in headers}
        row.update({
            "NAME": "Block Group 1, Census Tract 1, Frederick County, Maryland",
            "B25007_001E": "100", "B25007_002E": "70", "B25007_012E": "30",
            "B25035_001E": "1978", "B25035_001M": "4",
            "B19013_001E": "90000", "B19013_001M": "10000",
            "B25077_001E": "350000", "B25077_001M": "25000",
        })
        for var in acs_context.OLDER_OWNER + acs_context.OLDER_RENTER:
            row[var] = "2"
        for var in acs_context.OLDER_OWNER_MOE + acs_context.OLDER_RENTER_MOE:
            row[var] = "3"
        get.return_value.json.return_value = [headers, [row[h] for h in headers]]
        result = acs_context.fetch_block_group_context({
            "state": "24", "county": "021", "tract": "000100", "block_group": "1",
            "geoid": "240210001001"
        }, api_key="test")
        self.assertEqual(result["householders_55_plus_estimate"], 20)
        self.assertEqual(result["householders_55_plus_margin_of_error"], 9)
        self.assertEqual(result["householders_55_plus_share"], 0.2)
        self.assertEqual(result["owner_occupied_share"], 0.7)
        self.assertEqual(result["median_year_structure_built"], 1978)


if __name__ == "__main__":
    unittest.main()
