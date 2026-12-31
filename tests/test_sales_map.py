import json, pathlib, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from location import sales

class SaleMapTests(unittest.TestCase):
    def test_map_has_upcoming_90_day_and_past_year_presets(self):
        page = (pathlib.Path(__file__).resolve().parents[1] / "map.html").read_text(encoding="utf-8")
        self.assertIn('id="upcoming90View"', page)
        self.assertIn('id="pastYearView"', page)
        self.assertIn("function setUpcoming90()", page)
        self.assertIn("function setPastYear()", page)
        self.assertIn("addDays(n,-365)", page)
        self.assertIn("groupedByLocation", page)
        self.assertIn("events at this location", page)

    def test_map_exposes_latest_poll_and_authorized_full_run_controls(self):
        root = pathlib.Path(__file__).resolve().parents[1]
        page = (root / "map.html").read_text(encoding="utf-8")
        script = (root / "classified_discovery.js").read_text(encoding="utf-8")
        self.assertIn('id="classifiedRefresh"', page)
        self.assertIn('id="classifiedRunCollector"', page)
        self.assertIn("actions/workflows/collect.yml", script)
        self.assertIn("archive_url", script)
        workflow = (root / ".github/workflows/collect.yml").read_text(encoding="utf-8")
        self.assertIn("cp -r index.html map.html classified_discovery.js privacy.html", workflow)

    def test_default_search_radius_covers_the_broader_corridor(self):
        self.assertEqual(sales.DEFAULT_RADIUS_MILES, 100)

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

    def test_full_local_address_is_pinned_but_withheld_zip_only_is_not(self):
        with mock.patch.object(sales, "geocode_public_address") as geocode:
            geocode.return_value = {"latitude": 39.4, "longitude": -77.4, "geocoder": "test"}
            with tempfile.TemporaryDirectory() as folder:
                rows = [
                    {"id": "full", "title": "Estate Sale", "event_type": "public_sale",
                     "address": "5649B General Washington Dr", "city": "Alexandria",
                     "state": "VA", "zip": "22312", "event_date": "2026-12-29"},
                    {"id": "withheld", "title": "Estate Sale", "event_type": "public_sale",
                     "address": "Address withheld by advertiser", "city": "Finksburg",
                     "state": "MD", "zip": "21048", "event_date": "2027-01-02"},
                ]
                result = sales.enrich_sale_events(rows, cache_path=pathlib.Path(folder) / "cache.json")
                by_id = {row["id"]: row for row in result}
                self.assertEqual(by_id["full"]["geocode_status"], "matched")
                self.assertEqual(by_id["full"]["map_precision"], "address_range")
                self.assertEqual(by_id["withheld"]["geocode_status"], "location_not_specific")
                self.assertIsNone(by_id["withheld"].get("latitude"))
                self.assertIsNone(by_id["withheld"].get("address"))
                self.assertTrue(by_id["withheld"]["address_withheld"])
                geocode.assert_called_once()

    def test_withheld_address_placeholder_is_normalized_and_release_time_preserved(self):
        row = {
            "id": "withheld-release",
            "title": "Estate Sale",
            "event_type": "public_sale",
            "address": "Address withheld by advertiser, Finksburg, MD 21048, USA",
            "city": "Finksburg",
            "state": "MD",
            "zip": "21048",
            "location_release_at": "2027-01-01T09:00:00-05:00",
            "url": "https://example.com/sale",
        }
        with tempfile.TemporaryDirectory() as folder:
            result = sales.enrich_sale_events([row], cache_path=pathlib.Path(folder) / "cache.json")[0]
        self.assertIsNone(result["address"])
        self.assertIsNone(result["latitude"])
        self.assertIsNone(result["longitude"])
        self.assertTrue(result["address_withheld"])
        self.assertEqual(result["address_release_at"], "2027-01-01T09:00:00-05:00")
        self.assertEqual(result["source_url"], "https://example.com/sale")
        self.assertEqual(result["geocode_status"], "location_not_specific")

    def test_withheld_location_wording_never_uses_street_or_neighborhood_geocoding(self):
        rows = [
            {"id": "street-placeholder", "title": "Estate Sale", "event_type": "public_sale",
             "street_address": "Full address will be released after registration",
             "city": "Frederick", "state": "MD", "neighborhood": "Downtown"},
            {"id": "description-placeholder", "title": "Estate Sale", "event_type": "public_sale",
             "description": "The location is sent to attendees the night before the event.",
             "city": "Frederick", "state": "MD", "neighborhood": "Downtown"},
            {"id": "address-placeholder", "title": "Estate Sale", "event_type": "public_sale",
             "address": "Address withheld by advertiser",
             "city": "Frederick", "state": "MD", "neighborhood": "Downtown"},
        ]
        with mock.patch.object(sales, "geocode_public_address") as street_geo, \
             mock.patch.object(sales, "geocode_neighborhood") as neighborhood_geo, \
             tempfile.TemporaryDirectory() as folder:
            result = sales.enrich_sale_events(
                rows, cache_path=pathlib.Path(folder) / "cache.json"
            )
        self.assertEqual(len(result), 3)
        for row in result:
            with self.subTest(id=row["id"]):
                self.assertTrue(row["address_withheld"])
                self.assertIsNone(row["address"])
                self.assertIsNone(row["latitude"])
                self.assertIsNone(row["longitude"])
                self.assertIsNone(row["within_search_radius"])
                self.assertEqual(row["geocode_status"], "location_not_specific")
        street_geo.assert_not_called()
        neighborhood_geo.assert_not_called()

    def test_geocoded_sale_snapshot_round_trips_coordinates_and_precision(self):
        rows = [{
            "id": "historic-1", "title": "Public Sale", "event_date": "1914-03-25",
            "address": "28 East Third Street", "latitude": 39.4177, "longitude": -77.4099,
            "distance_miles": 0.2, "within_search_radius": True,
            "geocode_status": "matched", "map_precision": "address_range",
        }]
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "geocoded_sales.json"
            sales.save_geocoded_sale_events(rows, path=path, updated="2026-12-29T05:00:00Z")
            saved = json.loads(path.read_text(encoding="utf-8"))
            loaded = sales.load_sale_event_rows(path)
            self.assertEqual(saved["updated"], "2026-12-29T05:00:00Z")
            self.assertEqual(saved["default_radius_miles"], 100)
            self.assertEqual(loaded[0]["latitude"], 39.4177)
            self.assertEqual(loaded[0]["map_precision"], "address_range")

    def test_event_loader_handles_missing_or_invalid_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "missing.json"
            self.assertEqual(sales.load_sale_event_rows(path), [])
            path.write_text('{"events": "not-a-list"}', encoding="utf-8")
            self.assertEqual(sales.load_sale_event_rows(path), [])


if __name__ == "__main__":
    unittest.main()
