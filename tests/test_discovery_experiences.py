import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


class DiscoveryExperiencePageTests(unittest.TestCase):
    def test_visual_radar_is_a_dynamic_page_using_shared_favorites(self):
        html = (ROOT / "radar.html").read_text(encoding="utf-8")
        js = (ROOT / "radar.js").read_text(encoding="utf-8")
        self.assertIn('fetch("data/listings.json"', js)
        self.assertIn("AtticRadarSharedFavorites.connect()", js)
        self.assertIn("backend.setSaved", js)
        self.assertIn('src="radar.js"', html)
        self.assertIn('id="exportSaved"', html)
        self.assertIn("URL.createObjectURL", js)

    def test_visual_radar_uses_faceoff_preferences_for_personalized_ranking(self):
        js = (ROOT / "radar.js").read_text(encoding="utf-8")
        self.assertIn("attic-radar-faceoff-v1", js)
        self.assertIn("your Face-Off taste", js)
        self.assertIn("Math.min(.08", js)

    def test_sale_map_exposes_date_presets_and_date_inputs(self):
        html = (ROOT / "map.html").read_text(encoding="utf-8")
        self.assertIn('id="dateFrom"', html)
        self.assertIn('id="dateTo"', html)
        self.assertIn("function setFiveYears()", html)
        self.assertIn("function setToday()", html)
        self.assertIn("addYears(n,-5)", html)

    def test_visual_radar_has_dynamic_near_frederick_mode(self):
        html = (ROOT / "radar.html").read_text(encoding="utf-8")
        js = (ROOT / "radar.js").read_text(encoding="utf-8")
        self.assertIn('id="modeNear"', html)
        self.assertIn('id="saleRadius"', html)
        self.assertIn('data/geocoded_sales.json', js)
        self.assertIn("geocoded public sales within", js)
        self.assertIn("saleDirection", js)

    def test_price_watch_uses_observed_history_and_drop_feed(self):
        html = (ROOT / "price-watch.html").read_text(encoding="utf-8")
        js = (ROOT / "price-watch.js").read_text(encoding="utf-8")
        self.assertIn('fetch("data/price_history.json"', js)
        self.assertIn('fetch("data/price_drops.json"', js)
        self.assertIn("asking prices, not sold comps", html)
        self.assertIn('href="price-watch.html"', (ROOT / "index.html").read_text(encoding="utf-8"))

    def test_face_off_uses_live_data_and_shared_saves(self):
        html = (ROOT / "face-off.html").read_text(encoding="utf-8")
        js = (ROOT / "face-off.js").read_text(encoding="utf-8")
        self.assertIn('fetch("data/listings.json"', js)
        self.assertIn("backend.setSaved", js)
        self.assertIn("attic-radar-faceoff-v1", js)
        self.assertIn('src="face-off.js"', html)

    def test_both_experiences_are_linked_from_the_main_dashboard(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn('href="radar.html"', html)
        self.assertIn('href="face-off.html"', html)

    def test_excluded_terms_are_applied_in_both_new_discovery_views(self):
        for name in ("radar.js", "face-off.js"):
            source = (ROOT / name).read_text(encoding="utf-8")
            self.assertIn("sean", source.lower())
            self.assertIn("akademiks", source.lower())
            self.assertIn("mystery", source.lower())


if __name__ == "__main__":
    unittest.main()
