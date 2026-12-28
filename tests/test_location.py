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


    @mock.patch.dict("os.environ", {"GEOAPIFY_API_KEY": "test-secret"})
    @mock.patch.object(geocoding.requests, "get")
    def test_uses_geoapify_when_census_has_no_match(self, get):
        census = mock.Mock()
        census.raise_for_status.return_value = None
        census.json.return_value = {"result": {"addressMatches": []}}
        geoapify = mock.Mock()
        geoapify.raise_for_status.return_value = None
        geoapify.json.return_value = {"results": [{
            "lat": 39.41, "lon": -77.41, "country_code": "us",
            "rank": {"confidence": 0.92, "match_type": "building"}
        }]}
        get.side_effect = [census, geoapify]
        result = geocoding.geocode_public_address("123 Main St", "Frederick", "MD", "21701")
        self.assertEqual(result["geocoder"], "Geoapify Geocoding API")
        self.assertEqual(result["latitude"], 39.41)
        self.assertEqual(result["geocode_confidence"], 0.92)
        self.assertEqual(get.call_count, 2)
        self.assertNotIn("test-secret", str(result))

    @mock.patch.dict("os.environ", {"GEOAPIFY_API_KEY": "test-secret"})
    @mock.patch.object(geocoding.requests, "get")
    def test_rejects_low_confidence_geoapify_result(self, get):
        census = mock.Mock()
        census.raise_for_status.return_value = None
        census.json.return_value = {"result": {"addressMatches": []}}
        geoapify = mock.Mock()
        geoapify.raise_for_status.return_value = None
        geoapify.json.return_value = {"results": [{
            "lat": 39.41, "lon": -77.41, "country_code": "us",
            "rank": {"confidence": 0.3}
        }]}
        get.side_effect = [census, geoapify]
        self.assertIsNone(geocoding.geocode_public_address("ambiguous address"))


class ACSContextTests(unittest.TestCase):
    @mock.patch.object(acs_context.requests, "get")
    def test_returns_age_housing_income_and_value_ranges_with_moe(self, get):
        headers = [
            "NAME", "B25007_001E", "B25007_002E", "B25007_012E",
            *acs_context.AGE_OWNER_EST, *acs_context.AGE_RENTER_EST,
            *acs_context.AGE_OWNER_MOE, *acs_context.AGE_RENTER_MOE,
            *[f"B25034_{n:03d}{suffix}" for _, _, n in acs_context.STRUCTURE_BANDS for suffix in ("E", "M")],
            *[f"B19001_{n:03d}{suffix}" for _, _, n in acs_context.INCOME_BANDS for suffix in ("E", "M")],
            *[f"B25075_{n:03d}{suffix}" for _, _, n in acs_context.HOME_VALUE_BANDS for suffix in ("E", "M")],
        ]
        row = {key: "0" for key in headers}
        row.update({
            "NAME": "Block Group 1, Census Tract 1, Frederick County, Maryland",
            "B25007_001E": "100", "B25007_002E": "70", "B25007_012E": "30",
            "B25007_007E": "4", "B25007_017E": "2",
            "B25007_007M": "3", "B25007_017M": "2",
            "B25034_011E": "18", "B25034_011M": "4",
            "B19001_017E": "12", "B19001_017M": "5",
            "B25075_027E": "7", "B25075_027M": "3",
        })
        get.return_value.json.return_value = [headers, [row[h] for h in headers]]
        result = acs_context.fetch_block_group_context({
            "state": "24", "county": "021", "tract": "000100", "block_group": "1",
            "geoid": "240210001001"
        }, api_key="test")
        self.assertEqual(result["householder_age_55_plus_ranges"]["55_to_59"]["owner_occupied_estimate"], 4)
        self.assertEqual(result["householder_age_55_plus_ranges"]["55_to_59"]["renter_occupied_margin_of_error"], 2)
        self.assertEqual(result["structure_year_built_ranges"]["1939_or_earlier"]["estimate"], 18)
        self.assertEqual(result["structure_year_built_ranges"]["1939_or_earlier"]["margin_of_error"], 4)
        self.assertEqual(result["household_income_ranges_2024_dollars"]["200000_plus"]["estimate"], 12)
        self.assertEqual(result["owner_occupied_home_value_ranges"]["2000000_plus"]["estimate"], 7)
        self.assertEqual(result["owner_occupied_share"], 0.7)
        self.assertNotIn("median_year_structure_built", result)
        self.assertNotIn("median_household_income", result)
        self.assertNotIn("median_owner_occupied_home_value", result)


if __name__ == "__main__":
    unittest.main()
