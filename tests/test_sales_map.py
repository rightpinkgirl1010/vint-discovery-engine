import pathlib, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from location import sales

class SaleMapTests(unittest.TestCase):
    def test_classifies_sale_events(self):
        self.assertTrue(sales.is_sale_event({"title": "Estate Sale this weekend"}))
        self.assertTrue(sales.is_sale_event({"event_type": "yard_sale"}))
        self.assertFalse(sales.is_sale_event({"title": "Vintage leather handbag"}))

    def test_distance(self):
        self.assertAlmostEqual(sales.distance_miles(39.4143, -77.4105, 39.4143, -77.4105), 0, places=4)

    @mock.patch.object(sales, "geocode_public_address")
    def test_geocodes_only_explicit_addresses_and_caches(self, geocode):
        geocode.return_value = {"latitude": 39.4, "longitude": -77.4, "geoid": "240210001001"}
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "cache.json"
            rows = [{"title":"Estate Sale","address":"123 Main Street","city":"Frederick","state":"MD"},
                    {"title":"Yard Sale","city":"Frederick","state":"MD"}]
            result = sales.enrich_sale_events(rows, cache_path=path)
            self.assertEqual(result[0]["geocode_status"], "matched")
            self.assertEqual(result[1]["geocode_status"], "location_not_specific")
            self.assertEqual(geocode.call_count, 1)
            sales.enrich_sale_events(rows, cache_path=path)
            self.assertEqual(geocode.call_count, 1)

if __name__ == "__main__":
    unittest.main()
