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

    def test_radar_module_is_loaded_by_existing_ui_layer(self):
        self.assertIn("ensureVintageBagRadar", self.loader)
        self.assertIn('script.src = "vintage_bag_radar.js"', self.loader)
        self.assertIn('style.href = "vintage_bag_radar.css"', self.loader)

    def test_daily_edit_likes_price_watch_and_designer_guides_are_separate_sections(self):
        for element in ("arBagFeatured", "arBagDaily", "arBagLikes", "arBagDrops", "arBagGuides", "arBagDiscoveryLabels", "arBagRefs", "arBagStyleRefs"):
            self.assertIn('id="' + element + '"', self.ui)

    def test_wider_pinterest_archive_has_its_own_photo_carousel(self):
        self.assertIn("pinterest_style_references", self.ui)
        self.assertIn("pinterest_style_profile", self.ui)
        self.assertIn("function renderStyleRefs()", self.ui)
        self.assertIn("Your wider Pinterest style map", self.ui)
        self.assertIn("style references", self.ui)

    def test_bag_likes_are_separate_browser_local_storage(self):
        self.assertIn("attic-radar-bag-likes-v1", self.ui)
        self.assertIn("not mixed with shared Saved Finds", self.ui)

    def test_carousels_have_controls_and_price_history_visualization(self):
        self.assertIn("featured_today", self.ui)
        self.assertIn("data-bag-scroll", self.ui)
        self.assertIn("ar-bag-sparkline", self.ui)
        self.assertIn(".ar-bag-nav", self.css)
        self.assertIn(".ar-bag-sparkline", self.css)

    def test_likes_keep_a_snapshot_when_a_listing_disappears_from_the_feed(self):
        self.assertIn("liked_at:new Date().toISOString()", self.ui)
        self.assertIn("Not in latest feed", self.ui)
        self.assertIn("item.stale", self.ui)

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
        self.assertIn("ar-bag-guide-query-terms", self.ui)
        self.assertIn("data-bag-term", self.ui)
        self.assertIn("data-bag-like", self.ui)
        self.assertIn("ar-bag-guide-live-item", self.css)
        self.assertIn(".ar-bag-guide-searches", self.css)

    def test_hourly_collector_builds_and_persists_price_history(self):
        self.assertIn("build_bag_intelligence.py", self.workflow)
        for workflow in (self.workflow, self.match_workflow):
            for asset in ("quick_ux.js", "vintage_bag_radar.js", "vintage_bag_radar.css"):
                self.assertIn(asset, workflow)
        self.assertIn("data/bag_price_history.json", self.workflow)
        self.assertIn("data/bag_intelligence.json", self.workflow)
        self.assertIn("Refresh handbag radar after Pinterest matching", self.workflow)
        self.assertIn("Refresh handbag radar from latest Pinterest matches", self.match_workflow)

    def test_mobile_carousels_and_guides_are_responsive(self):
        self.assertIn("@media(max-width:620px)", self.css)
        self.assertIn("scroll-snap-type:x mandatory", self.css)


if __name__ == "__main__":
    unittest.main()
