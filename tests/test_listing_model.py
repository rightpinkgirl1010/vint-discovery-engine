import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from listing_model import money_minor_units, normalize_listing, safe_http_url
from marketplace_catalog import MARKETPLACES, get_capabilities, search_url

class ListingModelTests(unittest.TestCase):
    def test_money_minor_units(self):
        self.assertEqual(money_minor_units("$1,045.50"), 104550)
        self.assertIsNone(money_minor_units("not a price"))
        self.assertIsNone(money_minor_units("12.999"))

    def test_normalize_listing(self):
        row = normalize_listing({"title":"Vintage bag","url":"https://example.com/bag","platform":"Etsy","price":"$42.50"})
        self.assertEqual(row["price"], 4250)
        self.assertEqual(row["totalEstimatedCost"], 4250)
        self.assertEqual(row["availability"], "unknown")
        self.assertEqual(row["importStatus"], "manual")

    def test_rejects_private_and_malformed_urls(self):
        for url in ("http://127.0.0.1/item","http://192.168.1.2/item","http://172.16.0.1/item","http://[::1]/item","javascript:alert(1)","https://user:pass@example.com/item"):
            self.assertIsNone(safe_http_url(url))

    def test_manual_import_rejects_opaque_mystery_bundle(self):
        row = listing_model.normalize_listing({
            "title": "Mystery vintage clothing bundle",
            "description": "Random items chosen by seller.",
            "url": "https://example.com/listing/1",
            "source": "Depop",
        })
        self.assertIsNone(row)

    def test_manual_import_keeps_documented_bulk_lot(self):
        row = listing_model.normalize_listing({
            "title": "Lot of 10 vintage graphic tees",
            "description": "Ten shirts shown in the listing photos.",
            "url": "https://example.com/listing/2",
            "source": "Depop",
        })
        self.assertIsNotNone(row)

    def test_eight_marketplaces_have_search_links(self):
        self.assertEqual(len(MARKETPLACES), 8)
        for name in MARKETPLACES:
            self.assertTrue(get_capabilities(name)["searchAvailable"])
            self.assertTrue(get_capabilities(name)["manualImportAvailable"])
            self.assertTrue(search_url(name, "vintage bag").startswith("https://"))
        ebay = get_capabilities("eBay")
        self.assertTrue(ebay["automaticCollectionAvailable"])
        self.assertTrue(ebay["authenticationRequired"])
        self.assertEqual(ebay["status"], "credentials_required")

if __name__ == "__main__":
    unittest.main()
