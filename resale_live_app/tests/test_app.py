import unittest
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
                "price": "$42.50",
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
                "price": "$42",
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
