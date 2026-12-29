import unittest
import pathlib
from unittest.mock import patch

import app


class ResaleAppTests(unittest.TestCase):
    def setUp(self):
        app.app.config["TESTING"] = True
        self.client = app.app.test_client()

    def test_clean_removes_duplicates_and_infers_fields(self):
        rows = [
            {
                "platform": "Poshmark",
                "title": "Nike black sneakers",
                "price": "US$42.50",
                "currency": "",
                "image": "https://example.com/1.jpg",
                "url": "https://poshmark.com/listing/1",
                "description": "Used running shoes",
                "brand": "",
                "category": "",
            },
            {
                "platform": "Poshmark",
                "title": "Duplicate Nike sneaker",
                "price": "US$42",
                "currency": "",
                "image": "https://example.com/2.jpg",
                "url": "https://poshmark.com/listing/1",
                "description": "",
                "brand": "",
                "category": "",
            },
        ]
        cleaned = app.clean(rows)
        self.assertEqual(len(cleaned), 1)
        self.assertEqual(cleaned[0]["brand"], "Nike")
        self.assertEqual(cleaned[0]["category"], "Shoes")
        self.assertEqual(cleaned[0]["currency"], "USD")
        self.assertEqual(cleaned[0]["price_numeric"], 42.5)

    def test_parse_price_does_not_assume_bare_dollar_is_usd(self):
        self.assertEqual(app.parse_price("$42.50"), (42.5, ""))
        self.assertEqual(app.parse_price("C$42.50"), (42.5, "CAD"))
        self.assertEqual(app.parse_price("A$42.50"), (42.5, "AUD"))
        self.assertEqual(app.parse_price("US$42.50"), (42.5, "USD"))

    def test_normalize_preserves_currency_from_price_objects(self):
        rows = app.normalize("Poshmark", [{
            "title": "Vintage bag",
            "url": "https://poshmark.com/listing/example",
            "price": {"amount": "42.50", "currency": "CAD"},
        }])
        self.assertEqual(rows[0]["currency"], "CAD")
        self.assertEqual(app.clean(rows)[0]["currency"], "CAD")

    def test_frontend_labels_prices_without_currency_as_unverified(self):
        source = (pathlib.Path(__file__).resolve().parents[1] / "static" / "index.html").read_text(encoding="utf-8")
        self.assertIn("(currency unverified)", source)

    def test_search_requires_query(self):
        response = self.client.get("/api/search")
        self.assertEqual(response.status_code, 400)

    @patch("app.facebook_search")
    @patch("app.apify_search")
    def test_search_never_returns_mock_rows(self, apify_search, facebook_search):
        apify_search.return_value = ([], [
            {"platform": p, "status": "not_configured", "message": "Set APIFY_TOKEN"}
            for p in ("Poshmark", "Mercari", "Depop", "Vinted")
        ])
        facebook_search.return_value = ([], {
            "platform": "Facebook",
            "status": "not_configured",
            "message": "Set SEARCHAPI_KEY",
        })
        response = self.client.get("/api/search?q=nike")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data["listings"], [])
        self.assertEqual(len(data["sources"]), 5)

    def test_export_requires_list(self):
        response = self.client.post("/api/export", json={"listings": "bad"})
        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main()
