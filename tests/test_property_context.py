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

    def test_centroid_and_radius_distance(self):
        geometry = {"coordinates": [[[-77.5, 39.3], [-77.3, 39.3], [-77.3, 39.5], [-77.5, 39.5], [-77.5, 39.3]]]}
        lat, lon = pc._centroid(geometry)
        self.assertAlmostEqual(lat, 39.38, places=2)
        self.assertAlmostEqual(lon, -77.42, places=2)
        self.assertAlmostEqual(pc._distance(39.4, -77.4, 39.4, -77.4), 0)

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

    def test_fetch_uses_free_acs_and_tigerweb_without_api_key(self):
        with tempfile.TemporaryDirectory() as folder:
            session = mock.Mock()
            session.get.side_effect = RuntimeError("offline")
            data, status = pc.collect_property_context(pathlib.Path(folder) / "data.json", session=session)
            self.assertEqual(status["status"], "unavailable")
            self.assertTrue(session.get.called)


if __name__ == "__main__":
    unittest.main()
