import json, pathlib, sys, tempfile, unittest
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

    @mock.patch.object(sales, "geocode_public_address")
    def test_retries_previously_cached_no_match(self, geocode):
        geocode.return_value = {"latitude": 39.4, "longitude": -77.4, "geoid": "240210001001"}
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "cache.json"
            row = {"title": "Estate Sale", "address": "123 Main Street", "city": "Frederick", "state": "MD"}
            key = "address_range:" + sales._cache_key(("123 Main Street", "Frederick", "MD", ""))
            path.write_text('{"' + key + '": null}', encoding="utf-8")
            result = sales.enrich_sale_events([row], cache_path=path)
            self.assertEqual(result[0]["geocode_status"], "matched")
            geocode.assert_called_once()
            self.assertTrue(json.loads(path.read_text(encoding="utf-8"))[key])

    @mock.patch.object(sales, 'geocode_neighborhood')
    def test_uses_neighborhood_bullseye_when_street_address_is_withheld(self, geocode):
        geocode.return_value = {'latitude': 39.42, 'longitude': -77.39, 'geocode_precision': 'neighborhood_centroid'}
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / 'cache.json'
            row = {'title': 'Estate Sale', 'city': 'Frederick', 'state': 'MD', 'neighborhood': 'Downtown'}
            result = sales.enrich_sale_events([row], cache_path=path)
            self.assertEqual(result[0]['geocode_status'], 'neighborhood_approximate')
            self.assertEqual(result[0]['map_precision'], 'neighborhood')
            self.assertEqual(result[0]['latitude'], 39.42)
            geocode.assert_called_once_with('Downtown', 'Frederick', 'MD', '')

    def test_city_only_listing_does_not_get_a_guessed_pin(self):
        with tempfile.TemporaryDirectory() as folder:
            result = sales.enrich_sale_events([{'title': 'Yard Sale', 'city': 'Frederick', 'state': 'MD'}], cache_path=pathlib.Path(folder) / 'cache.json')
            self.assertEqual(result[0]['geocode_status'], 'location_not_specific')
            self.assertNotIn('latitude', result[0])

if __name__ == "__main__":
    unittest.main()
