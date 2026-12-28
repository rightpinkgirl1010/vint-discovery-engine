import unittest

from providers import normalize_apify_record


class ProviderTests(unittest.TestCase):
    def test_apify_record_normalization_supports_common_field_names(self):
        record = {
            "title": "Vintage leather purse",
            "url": "https://poshmark.com/listing/123",
            "price": "$25",
            "currency": "USD",
            "image_url": "https://example.com/purse.jpg",
            "description": "Black purse",
        }
        normalized = normalize_apify_record(record)
        self.assertEqual(normalized["platform"], "Poshmark")
        self.assertEqual(normalized["title"], "Vintage leather purse")
        self.assertEqual(normalized["image"], "https://example.com/purse.jpg")

    def test_apify_record_rejects_unknown_marketplace(self):
        record = {
            "title": "Example",
            "url": "https://example.com/item/1",
            "platform": "Other",
        }
        self.assertIsNone(normalize_apify_record(record))


if __name__ == "__main__":
    unittest.main()
