import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from listing_filters import filter_ambiguous_bundles, is_ambiguous_bundle


class DocumentedBundlePolicy(unittest.TestCase):
    def test_rejects_opaque_mystery_and_blind_bundles(self):
        self.assertTrue(is_ambiguous_bundle(
            "Vintage graphic tee mystery bundle",
            "Pre-loved graphic T-shirt bundle. Unisex sizing from XS/S through L/XL; check seller measurements and exact bundle contents.",
        ))
        self.assertTrue(is_ambiguous_bundle(
            "Fully Blind Mystery Box - Womens",
            "A surprise assortment selected by the seller.",
        ))
        self.assertTrue(is_ambiguous_bundle(
            "Jacket Only - Womens Mystery Box",
            "One randomly selected jacket.",
        ))

    def test_rejects_undocumented_grab_bags_and_assorted_lots(self):
        self.assertTrue(is_ambiguous_bundle("Grab bag of assorted accessories", "Contents vary by order."))
        self.assertTrue(is_ambiguous_bundle("Bulk lot of assorted clothing", "Random mixed items."))

    def test_keeps_documented_mystery_lot_with_multiple_item_types(self):
        self.assertFalse(is_ambiguous_bundle(
            "Vintage 10-Piece Mystery Clothing Bundle",
            "Ten-piece vintage/Y2K clothing bundle advertised with mixed shirts, pants, and jackets.",
        ))

    def test_keeps_grab_bag_when_contents_are_itemized(self):
        self.assertFalse(is_ambiguous_bundle(
            "Vintage grab bag",
            "Contents include 3 graphic tees, 2 skirts, and 1 black leather jacket.",
        ))

    def test_keeps_documented_bulk_lots(self):
        self.assertFalse(is_ambiguous_bundle("Lot of 10 vintage graphic tees", "Ten shirts shown in the listing photos."))
        self.assertFalse(is_ambiguous_bundle("Bundle of 3 handbags", "Three brown leather handbags shown."))

    def test_regular_single_item_is_not_treated_as_a_bundle(self):
        self.assertFalse(is_ambiguous_bundle("Vintage black leather jacket", "One vintage jacket in excellent condition."))

    def test_filter_removes_only_ambiguous_records(self):
        rows = [
            {"id": "1", "title": "Mystery clothing bundle", "description": "Random items."},
            {"id": "2", "title": "Lot of 10 graphic tees", "description": "Ten shirts shown."},
            {"id": "3", "title": "Vintage leather jacket", "description": "Single jacket."},
        ]
        kept, excluded = filter_ambiguous_bundles(rows)
        self.assertEqual([row["id"] for row in kept], ["2", "3"])
        self.assertEqual(excluded, 1)


if __name__ == "__main__":
    unittest.main()
