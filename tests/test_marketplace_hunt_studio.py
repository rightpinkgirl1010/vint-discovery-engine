"""Regression checks for the Marketplace Hunt Studio integration."""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


class MarketplaceHuntStudioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ui = (ROOT / "attic_radar_ui_v2.js").read_text(encoding="utf-8")
        cls.js = (ROOT / "marketplace_hunt_studio.js").read_text(encoding="utf-8")
        cls.css = (ROOT / "marketplace_hunt_studio.css").read_text(encoding="utf-8")
        cls.index = (ROOT / "index.html").read_text(encoding="utf-8")

    def test_studio_is_loaded_by_existing_ui_layer_without_index_edits(self):
        self.assertIn("ensureMarketplaceHuntStudio", self.ui)
        self.assertIn('script.src = "marketplace_hunt_studio.js"', self.ui)
        self.assertIn('style.href = "marketplace_hunt_studio.css"', self.ui)
        self.assertIn('id="marketSearchFilter"', self.index)
        self.assertIn('id="marketplaceLinks"', self.index)

    def test_curated_hunting_lanes_cover_requested_discovery_types(self):
        for lane in ("Vintage bags", "Plus-size vintage", "Men's baggy streetwear",
                     "Wide-fit shoes", "Y2K, goth", "Overlooked & mislabelled",
                     "Jewelry & accessories"):
            self.assertIn(lane, self.js)

    def test_all_twelve_destinations_are_available(self):
        for site in ("eBay", "Mercari", "Depop", "Poshmark", "Grailed", "Etsy",
                     "The RealReal", "ShopGoodwill", "GoodwillFinds", "OfferUp",
                     "Facebook Marketplace", "Craigslist DC/MD"):
            self.assertIn('["' + site + '"', self.js)

    def test_saved_hunts_are_local_and_bounded(self):
        self.assertIn("attic-radar-saved-hunts-v1", self.js)
        self.assertIn("state.saved.slice(0,20)", self.js)
        self.assertIn("Browser storage is unavailable", self.js)

    def test_no_scraping_claims_or_inflated_inventory(self):
        self.assertIn("does not pretend these links are collected inventory", self.js)
        self.assertNotIn("fetch(", self.js)
        self.assertNotIn("setInterval(", self.js)

    def test_responsive_and_accessible_controls(self):
        self.assertIn("aria-live", self.js)
        self.assertIn("@media(max-width:620px)", self.css)
        self.assertIn(":focus-visible", self.css)


if __name__ == "__main__":
    unittest.main()
