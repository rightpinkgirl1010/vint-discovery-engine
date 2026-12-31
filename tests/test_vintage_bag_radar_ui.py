"""Static integration checks for the vintage handbag radar UI."""
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parent.parent


class VintageBagRadarUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.loader = (ROOT / "quick_ux.js").read_text(encoding="utf-8")
        cls.ui = (ROOT / "vintage_bag_radar.js").read_text(encoding="utf-8")
        cls.css = (ROOT / "vintage_bag_radar.css").read_text(encoding="utf-8")
        cls.workflow = (ROOT / ".github" / "workflows" / "collect.yml").read_text(encoding="utf-8")
        cls.match_workflow = (ROOT / ".github" / "workflows" / "match-pinterest.yml").read_text(encoding="utf-8")

    def test_radar_mount_does_not_read_data_before_fetch_finishes(self):
        self.assertIn("((payload && payload.pinterest_style_profile) || {})", self.ui)
        self.assertIn("fetch(\"data/bag_intelligence.json\"", self.ui)
        self.assertIn("data/shoe_intelligence.json", self.ui)

    def test_radar_module_is_loaded_by_existing_ui_layer(self):
        self.assertIn("ensureVintageBagRadar", self.loader)
        self.assertIn('script.src = "vintage_bag_radar.js"', self.loader)
        self.assertIn('style.href = "vintage_bag_radar.css"', self.loader)

    def test_daily_edit_likes_price_watch_and_designer_guides_are_separate_sections(self):
        for element in ("arBagFeatured", "arBagDaily", "arBagLikes", "arBagDrops", "arBagGuides", "arBagDiscoveryLabels", "arBagRefs", "arBagStyleRefs"):
            self.assertIn('id="' + element + '"', self.ui)

    def test_bag_and_shoe_likes_use_the_public_shared_saved_finds_backend(self):
        self.assertIn("AtticRadarFavoritesBackend", self.ui)
        self.assertIn("sharedBackend.setSaved", self.ui)
        self.assertNotIn("attic-radar-bag-likes-v1", self.ui)
        self.assertNotIn("attic-radar-shoe-likes-v2", self.ui)
        self.assertIn("shared saves", self.ui)
        index = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn("window.AtticRadarFavoritesBackend=favoriteBackend", index)
        self.assertIn("attic-radar:favorites-backend-ready", index)

    def test_bag_and_shoe_saved_ids_are_also_in_the_public_inventory(self):
        import json
        listings = json.loads((ROOT / "data" / "listings.json").read_text(encoding="utf-8"))["listings"]
        listing_ids = {str(item.get("id")) for item in listings}
        for filename in ("bag_intelligence.json", "shoe_intelligence.json"):
            payload = json.loads((ROOT / "data" / filename).read_text(encoding="utf-8"))
            ids = {str(item.get("id")) for item in payload.get("tracked_listings", [])}
            self.assertTrue(ids.issubset(listing_ids), filename)

    def test_carousels_have_controls_and_price_history_visualization(self):
        self.assertIn("featured_today", self.ui)
        self.assertIn("data-bag-scroll", self.ui)
        self.assertIn("ar-bag-sparkline", self.ui)
        self.assertIn(".ar-bag-nav", self.css)
        self.assertIn(".ar-bag-sparkline", self.css)

    def test_likes_are_derived_from_shared_ids_not_browser_snapshots(self):
        self.assertIn("sharedIds.has(String(item.id))", self.ui)
        self.assertIn("sharedBackend.setSaved", self.ui)
        self.assertNotIn("liked_at:new Date().toISOString()", self.ui)
        self.assertNotIn("attic-radar-bag-likes-v1", self.ui)
        self.assertNotIn("attic-radar-shoe-likes-v2", self.ui)

    def test_listing_photos_and_prices_are_loaded_from_generated_data(self):
        self.assertIn('fetch("data/bag_intelligence.json"', self.ui)
        self.assertIn("item.image", self.ui)
        self.assertIn("price_drop_percent", self.ui)
        self.assertIn("price_guide_label", self.ui)
        self.assertIn("brand_priority", self.ui)
        self.assertIn("Designer / heritage", self.ui)
        self.assertIn(".ar-bag-priority-tag", self.css)
        self.assertIn("Good buy target:", self.ui)
        self.assertIn("price_guide_evidence_type", self.ui)
        self.assertIn("is-unavailable", self.ui)
        self.assertIn(".is-unavailable", self.css)

    def test_under_the_radar_labels_have_their_own_expandable_shelf(self):
        self.assertIn("discovery_labels", self.ui)
        self.assertIn("More under-the-radar labels worth searching", self.ui)

    def test_designer_guides_link_to_multiple_resale_marketplaces(self):
        for site in ("eBay", "Poshmark", "Depop", "Mercari", "Etsy",
                     "The RealReal", "Vestiaire", "Grailed", "ShopGoodwill",
                     "GoodwillFinds", "OfferUp", "Facebook Marketplace", "Craigslist DC/MD"):
            self.assertIn('["' + site + '"', self.ui)
        self.assertIn("ar-bag-guide-searches", self.ui)
        self.assertIn("data-bag-like", self.ui)
        self.assertIn("ar-bag-guide-live-item", self.css)
        self.assertIn(".ar-bag-guide-searches", self.css)

    def test_hourly_collector_builds_and_persists_price_history(self):
        self.assertIn("build_bag_intelligence.py", self.workflow)
        for asset in ("quick_ux.js", "vintage_bag_radar.js", "vintage_bag_radar.css"):
            self.assertIn(asset, self.workflow)
        # Pinterest matching now copies every root browser asset, not a brittle allowlist.
        self.assertIn("for file in ./*.html ./*.css ./*.js", self.match_workflow)
        self.assertIn('cp "$file" _site/', self.match_workflow)
        self.assertIn("data/bag_price_history.json", self.workflow)
        self.assertIn("data/bag_intelligence.json", self.workflow)
        self.assertIn("Refresh handbag radar after Pinterest matching", self.workflow)
        self.assertIn("Refresh handbag radar from latest Pinterest matches", self.match_workflow)

    def test_mobile_carousels_and_guides_are_responsive(self):
        self.assertIn("@media(max-width:620px)", self.css)
        self.assertIn("scroll-snap-type:x mandatory", self.css)


if __name__ == "__main__":
    unittest.main()
