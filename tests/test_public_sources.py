import pathlib
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from location import public_sources


class PublicSourceTests(unittest.TestCase):
    def test_weather_is_explicitly_forecast_data(self):
        with patch.object(public_sources, "_get", side_effect=[
            {"properties": {"forecast": "https://api.weather.gov/gridpoints/LWX/50,50/forecast"}},
            {"properties": {"periods": [{
                "name": "Today", "temperature": 42, "temperatureUnit": "F",
                "shortForecast": "Partly Sunny",
                "probabilityOfPrecipitation": {"value": 10},
            }]}}
        ]):
            result = public_sources.collect_weather()
        self.assertEqual(result["status"], "ok")
        self.assertIn("Forecast only", result["message"])
        self.assertEqual(result["periods"][0]["temperature"], 42)

    def test_loc_publication_date_is_not_a_sale_date(self):
        item = {
            "id": "https://www.loc.gov/resource/sn123/1924-04-12/ed-1/",
            "title": "Frederick County estate sale advertisement",
            "date": "1924-04-12",
            "description": ["Estate sale classified notice"],
        }
        with patch.object(public_sources, "_get", return_value={"results": [item]}), patch("time.sleep"):
            rows, status = public_sources.collect_loc()
        self.assertEqual(len(rows), 1)  # repeated search hits are deduplicated
        self.assertEqual(rows[0]["publication_date"], "1924-04-12")
        self.assertNotIn("event_date", rows[0])
        self.assertEqual(rows[0]["event_type"], "archive_discovery")
        self.assertIn("publication date is not a sale date", rows[0]["description"].lower())
        self.assertEqual(rows[0]["ocr_excerpt"], "")
        self.assertIn("did not include its OCR text", rows[0]["description"])


    def test_chronicling_america_page_search_returns_more_than_ten_unverified_leads(self):
        results = [{
            "id": f"https://www.loc.gov/resource/sn123/{1900 + i}-01-01/ed-1/",
            "title": f"Frederick public sale notice {i}",
            "date": f"{1900 + i}-01-01",
            "full_text": "PUBLIC SALE household goods in Frederick Maryland",
        } for i in range(12)]
        with patch.object(public_sources, "_get", side_effect=[{"results": results}] * 4) as request, patch("time.sleep"):
            rows, status = public_sources.collect_loc()
        self.assertGreater(len(rows), 10)
        self.assertEqual(status["count"], len(rows))
        self.assertTrue(all(row["event_type"] == "archive_discovery" for row in rows))
        self.assertTrue(all(row["sale_date_verified"] is False for row in rows))
        self.assertTrue(all("PUBLIC SALE" in row["ocr_excerpt"] for row in rows))
        self.assertTrue(all("event_date" not in row for row in rows))
        self.assertTrue(all(row["url"].startswith("https://www.loc.gov/resource/") for row in rows))
        self.assertEqual(request.call_args_list[0].args[0], "https://www.loc.gov/collections/chronicling-america/")
        params = request.call_args_list[0].args[1]
        self.assertEqual(params["dl"], "page")
        self.assertEqual(params["qs"], "public sale Frederick")
        self.assertEqual(params["location_state"], "maryland")

    def test_parcel_summary_does_not_request_geometry_or_owner_fields(self):
        calls = []
        def fake_get(url, params=None):
            calls.append((url, params or {}))
            if url.endswith("MapServer"):
                return {"layers": [{"id": 0, "name": "Parcels"}]}
            if url.endswith("/0"):
                return {"fields": [
                    {"name": "OWNER_NAME"}, {"name": "TOTALVALUE"},
                    {"name": "PARCEL_ID"}, {"name": "OBJECTID"},
                ]}
            return {"features": [{"attributes": {"TOTALVALUE": 250000}},
                                 {"attributes": {"TOTALVALUE": 450000}}]}
        with patch.object(public_sources, "_get", side_effect=fake_get):
            result = public_sources._parcel_summary("https://example.test/MapServer", "Test")
        query = calls[-1][1]
        self.assertEqual(result["median_assessed_value"], 350000)
        self.assertEqual(query["outFields"], "TOTALVALUE")
        self.assertEqual(query["returnGeometry"], "false")


if __name__ == "__main__":
    unittest.main()
