"""Regression coverage for the Daily Hunt Board integration."""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


class DailyHuntBoardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.board = (ROOT / "daily_hunt_board.js").read_text(encoding="utf-8")
        cls.radar = (ROOT / "vintage_bag_radar.js").read_text(encoding="utf-8")

    def test_board_is_loaded_from_existing_bag_radar_module(self):
        self.assertIn("daily_hunt_board.js", self.radar)
        self.assertIn('var BOARD_ID = "arDailyHuntBoard"', self.board)

    def test_six_hunt_lanes_cover_attic_and_underdescribed_language(self):
        for phrase in ("grandma purse lot vintage", "mom's old handbags closet cleanout",
                       "attic cleanout vintage purses", "old brown leather pocketbook",
                       "estate lot leather purses identified", "Frederick MD estate sale handbags"):
            self.assertIn(phrase, self.board)

    def test_all_marketplace_searches_are_manual_and_labeled(self):
        for platform in ("eBay", "Mercari", "Depop", "Poshmark", "Grailed", "Etsy",
                         "The RealReal", "ShopGoodwill", "GoodwillFinds", "OfferUp",
                         "Facebook Marketplace", "Craigslist DC/MD"):
            self.assertIn(platform, self.board)
        self.assertIn("manual marketplace searches", self.board)
        self.assertIn("manual destinations", self.board)

    def test_price_shelf_does_not_claim_sold_market_value(self):
        self.assertIn("below_researched_buy_band", self.board)
        self.assertIn("not a verified below-market claim", self.board)
        self.assertIn("Asking-price history", self.board)

    def test_grail_cards_label_reference_photos_honestly(self):
        self.assertIn("not a verified photo of this model", self.board)
        self.assertIn("not found in current feed", self.board)
        self.assertIn("function unlistedModels", self.board)
        self.assertIn("var imageRefs = refs.filter", self.board)
        self.assertIn("data/pinterest_manifest.json", self.board)
        self.assertIn("pinterestManifest.items", self.board)
        self.assertIn("not found in feed or Pinterest metadata", self.board)
        self.assertIn("Brand mentioned in description", self.board)

    def test_review_queue_and_saved_hunts_are_browser_local_but_likes_are_shared(self):
        self.assertIn("attic-radar-investigation-queue-v1", self.board)
        self.assertIn("attic-radar-daily-hunts-v1", self.board)
        self.assertIn("writeStore", self.board)
        self.assertIn("data-hunt-like", self.board)
        self.assertIn("AtticRadarFavoritesBackend", self.board)
        self.assertIn("backend.setSaved", self.board)
        self.assertNotIn("attic-radar-bag-likes-v1", self.board)
        self.assertIn("Possible brand correction", self.board)
        self.assertIn("arDailyReviewBrand", self.board)
        self.assertIn("arDailyHuntStatus", self.board)

    def test_existing_bag_and_shoe_modules_are_not_replaced(self):
        self.assertIn("arBagFeatured", self.radar)
        self.assertIn("arShoeRadar", self.radar)
        self.assertIn("data/shoe_intelligence.json", self.radar)
        self.assertIn("daily_hunt_board.js", (ROOT / ".github/workflows/collect.yml").read_text(encoding="utf-8"))
        self.assertIn('      - "vintage_bag_radar.js"', (ROOT / ".github/workflows/collect.yml").read_text(encoding="utf-8"))
        self.assertIn("node --check daily_hunt_board.js", (ROOT / ".github/workflows/feature-tests.yml").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
