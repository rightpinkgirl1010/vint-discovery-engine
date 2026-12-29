import math
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from route_planner import EARTH_RADIUS_MILES, haversine_miles, plan_weekend_route


class TestRoutePlanner(unittest.TestCase):
    def test_distance_filtering(self):
        origin = (39.4143, -77.4105)
        events = [
            {"name": "Close", "latitude": 39.4200, "longitude": -77.4150},
            {"name": "Far", "latitude": 40.7128, "longitude": -74.0060},
        ]
        route = plan_weekend_route(events, origin=origin, max_miles=10.0)
        self.assertEqual([e["name"] for e in route], ["Close"])

    def test_nearest_neighbor_ordering_and_cumulative_mileage(self):
        origin = (39.4143, -77.4105)
        events = [
            {"name": "Stop C", "latitude": 39.4500, "longitude": -77.4105},
            {"name": "Stop A", "latitude": 39.4200, "longitude": -77.4105},
            {"name": "Stop B", "latitude": 39.4350, "longitude": -77.4105},
        ]
        route = plan_weekend_route(events, origin=origin, max_miles=25.0)
        self.assertEqual([e["name"] for e in route], ["Stop A", "Stop B", "Stop C"])

        expected_leg1 = haversine_miles(39.4143, -77.4105, 39.4200, -77.4105)
        expected_leg2 = haversine_miles(39.4200, -77.4105, 39.4350, -77.4105)
        expected_leg3 = haversine_miles(39.4350, -77.4105, 39.4500, -77.4105)

        self.assertAlmostEqual(route[0]["leg_miles"], round(expected_leg1, 2), places=2)
        self.assertAlmostEqual(route[1]["leg_miles"], round(expected_leg2, 2), places=2)
        self.assertAlmostEqual(route[2]["leg_miles"], round(expected_leg3, 2), places=2)
        self.assertAlmostEqual(
            route[2]["cumulative_miles"],
            round(expected_leg1 + expected_leg2 + expected_leg3, 2),
            places=2,
        )

    def test_skips_missing_and_invalid_coordinates(self):
        origin = (39.4143, -77.4105)
        events = [
            {"name": "Missing"},
            {"name": "Non-numeric", "latitude": "abc", "longitude": -77.41},
            {"name": "Boolean", "latitude": True, "longitude": -77.41},
            {"name": "NaN", "latitude": float("nan"), "longitude": -77.41},
            {"name": "Inf", "latitude": float("inf"), "longitude": -77.41},
            {"name": "OutOfRangeLat", "latitude": 91.0, "longitude": -77.41},
            {"name": "OutOfRangeLon", "latitude": 39.42, "longitude": -181.0},
            {"name": "Valid", "latitude": 39.42, "longitude": -77.41},
            "not-a-dict",
        ]
        route = plan_weekend_route(events, origin=origin, max_miles=25.0)
        self.assertEqual([e["name"] for e in route], ["Valid"])

    def test_lat_lon_lng_fallbacks(self):
        origin = (39.4143, -77.4105)
        events = [
            {"name": "LatLon", "lat": 39.4200, "lon": -77.4105},
            {"name": "LatLng", "lat": 39.4300, "lng": -77.4105},
            {"name": "PrimaryWins", "latitude": 39.4150, "longitude": -77.4105, "lat": 0.0, "lon": 0.0},
        ]
        route = plan_weekend_route(events, origin=origin, max_miles=25.0)
        self.assertEqual([e["name"] for e in route], ["PrimaryWins", "LatLon", "LatLng"])

    def test_antipodal_clamping(self):
        dist = haversine_miles(0.0, 0.0, 0.0, 180.0)
        self.assertTrue(math.isfinite(dist))
        self.assertAlmostEqual(dist, math.pi * EARTH_RADIUS_MILES, places=2)
        dist_poles = haversine_miles(90.0, 0.0, -90.0, 0.0)
        self.assertTrue(math.isfinite(dist_poles))
        self.assertAlmostEqual(dist_poles, math.pi * EARTH_RADIUS_MILES, places=2)


if __name__ == "__main__":
    unittest.main()
