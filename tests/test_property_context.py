import pathlib
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from location import property_context as pc


class PropertyContextTests(unittest.TestCase):
    def test_dominant_value_band_is_a_range_not_an_appraisal(self):
        values = {"B25075_015E": "12", "B25075_016E": "27", "B25075_017E": "4"}
        label, count = pc._dominant(values, pc.HOME_BANDS, "B25075")
        self.assertEqual(label, "$125,000–$149,999")
        self.assertEqual(count, 27)

    def test_mean_build_year_weights_all_census_construction_bands(self):
        values = {
            "B25034_002E": "10",  # 2020 or later
            "B25034_003E": "10",  # 2010-2019
            "B25034_011E": "20",  # 1939 or earlier
        }
        self.assertEqual(pc._mean_build_year(values), 1974)

    def test_mean_build_year_returns_none_when_counts_are_missing(self):
        self.assertIsNone(pc._mean_build_year({}))

    def test_centroid_and_radius_distance(self):
        geometry = {"coordinates": [[[-77.5, 39.3], [-77.3, 39.3], [-77.3, 39.5], [-77.5, 39.5], [-77.5, 39.3]]]}
        lat, lon = pc._centroid(geometry)
        self.assertAlmostEqual(lat, 39.38, places=2)
        self.assertAlmostEqual(lon, -77.42, places=2)
        self.assertAlmostEqual(pc._distance(39.4, -77.4, 39.4, -77.4), 0)
        self.assertEqual(pc.RADIUS_MILES, 100)

    @mock.patch.dict("os.environ", {}, clear=True)
    def test_missing_census_key_is_reported_without_network(self):
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "property_context.json"
            path.write_text('{"features":[{"properties":{"geoid":"240210001001"}}]}')
            data, status = pc.collect_property_context(path)
            self.assertEqual(len(data["features"]), 1)
            self.assertEqual(status["status"], "credentials_required")
            self.assertIn("CENSUS_API_KEY", status["message"])

    @mock.patch.dict("os.environ", {"CENSUS_API_KEY": "test-key"})
    def test_source_failure_preserves_last_good_snapshot(self):
        class Broken:
            def get(self, *args, **kwargs):
                raise RuntimeError("offline")
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "property_context.json"
            path.write_text('{"features":[{"properties":{"geoid":"240210001001"}}]}')
            data, status = pc.collect_property_context(path, session=Broken())
            self.assertEqual(len(data["features"]), 1)
            self.assertEqual(status["status"], "stale")

    @mock.patch.dict("os.environ", {"CENSUS_API_KEY": "test-key"})
    def test_fetch_uses_free_acs_and_tigerweb_with_api_key(self):
        with tempfile.TemporaryDirectory() as folder:
            session = mock.Mock()
            session.get.side_effect = RuntimeError("offline")
            with mock.patch.object(pc.time, "sleep"):
                data, status = pc.collect_property_context(pathlib.Path(folder) / "data.json", session=session)
            self.assertEqual(status["status"], "unavailable")
            self.assertTrue(session.get.called)
    @mock.patch.dict("os.environ", {"CENSUS_API_KEY": "test-key"})
    def test_snapshot_includes_area_home_value_but_not_resident_age(self):
        feature = {
            "properties": {"GEOID": "240210001001", "NAME": "Block Group 1"},
            "geometry": {"coordinates": [[[-77.5, 39.3], [-77.3, 39.3], [-77.3, 39.5], [-77.5, 39.5], [-77.5, 39.3]]]},
        }
        requested_variables = []

        def json_get(_session, _url, params, _timeout):
            variables = params["get"].split(",")
            requested_variables.extend(variables)
            values = {
                "NAME": "Block Group 1",
                "B19013_001E": "85000",
                "B25077_001E": "425000",
                "B25034_002E": "10",
                "state": "24",
                "county": "021",
                "tract": "000100",
                "block group": "1",
            }
            return [variables + ["state", "county", "tract", "block group"],
                    [values.get(name, "0") for name in variables + ["state", "county", "tract", "block group"]]]

        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(pc, "_fetch_boundaries", return_value=[feature]), \
                mock.patch.object(pc, "_json_get", side_effect=json_get), \
                mock.patch.object(pc.time, "sleep"):
            snapshot, status = pc.collect_property_context(pathlib.Path(folder) / "data.json")

        self.assertEqual(status["status"], "ok")
        properties = snapshot["features"][0]["properties"]
        self.assertEqual(properties["median_owner_home_value_estimate"], 425000)
        self.assertEqual(properties["median_household_income"], 85000)
        self.assertNotIn("B01002_001E", requested_variables)
        self.assertNotIn("median_age_estimate", properties)

    def test_sale_observations_are_aggregated_by_block_group_and_date(self):
        snapshot = {"features": [
            {"properties": {"geoid": "240210001001"}},
            {"properties": {"geoid": "240210001002"}},
        ]}
        events = [
            {"id": "a", "geoid": "240210001001", "event_date": "2026-12-28"},
            {"id": "a", "geoid": "240210001001", "event_date": "2026-12-28"},
            {"id": "b", "geoid": "240210001001", "event_date": "2026-12-29"},
            {"id": "c", "geoid": "240210001002", "event_date": "2026-12-28", "within_search_radius": False},
            {"id": "d", "geoid": "bad", "event_date": "2026-12-28"},
        ]
        with tempfile.TemporaryDirectory() as folder:
            result = pc.attach_sale_observations(snapshot, events, pathlib.Path(folder) / "data.json")
        self.assertEqual(result["features"][0]["properties"]["observed_sale_dates"], ["2026-12-28", "2026-12-29"])
        self.assertEqual(result["features"][1]["properties"]["observed_sale_dates"], [])
        self.assertIn("do not alter ACS home-value bands", result["sale_observations_note"])


if __name__ == "__main__":
    unittest.main()
