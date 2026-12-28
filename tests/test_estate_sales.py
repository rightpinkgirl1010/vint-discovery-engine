import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from estate_sales import _normalize


class EstateSalesTests(unittest.TestCase):
    def test_normalizes_public_sale_and_coordinates(self):
        row = _normalize({"sale_id": "123", "title": "Estate sale", "city": "Frederick",
                          "state": "MD", "latitude": 39.4, "longitude": -77.4,
                          "starts_at_local": "2026-12-30", "address_available_at": "2026-12-29T09:00:00-05:00", "url": "https://www.estatesales.net/MD/Frederick/123"})
        self.assertEqual(row["event_type"], "public_sale")
        self.assertEqual(row["source"], "EstateSales.net")
        self.assertEqual(row["latitude"], 39.4)
        self.assertEqual(row["id"], "estatesales|123")
        self.assertEqual(row["location_release_at"], "2026-12-29T09:00:00-05:00")


if __name__ == "__main__":
    unittest.main()
