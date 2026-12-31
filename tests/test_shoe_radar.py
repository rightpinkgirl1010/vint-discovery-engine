import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


class ShoeRadarTests(unittest.TestCase):
    def test_tab_uses_bag_parity_discovery_shelves(self):
        ui = (ROOT / "vintage_bag_radar.js").read_text(encoding="utf-8")
        for text in (
            'data-radar-tab="shoes"',
            "data/shoe_guide.json",
            "data/shoe_intelligence.json",
            "AtticRadarFavoritesBackend",
            "sharedBackend.setSaved",
            "data/shoe_intelligence.json",
            "arShoeRefs",
            "arShoeFeatured",
            "arShoeDaily",
            "arShoeDrops",
            "arShoeLikes",
            "arShoeDesigners",
            "arShoeNiche",
            "data-shoe-scroll",
            "ar-bag-featured",
            "ar-bag-carousel",
            "ar-bag-guide-searches",
        ):
            self.assertIn(text, ui)

    def test_shoe_guide_has_designer_and_niche_discovery(self):
        data = json.loads((ROOT / "data/shoe_guide.json").read_text(encoding="utf-8"))
        brands = data["brands"]
        self.assertGreaterEqual(len(brands), 45)
        self.assertTrue(all(b["low"] < b["high"] and b["size"] for b in brands))
        self.assertTrue(any("Designer" in b["tier"] or "heritage" in b["tier"].lower() for b in brands))
        self.assertTrue(any(b["name"] == "Fornarina" for b in brands))
        self.assertTrue(any(b["name"] == "John Fluevog" for b in brands))
        self.assertGreaterEqual(len(data["search_terms"]), 12)
        self.assertIn("not appraisals", data["method_note"].lower())

    def test_shoe_tab_uses_real_pinterest_images_and_size_caveats(self):
        ui = (ROOT / "vintage_bag_radar.js").read_text(encoding="utf-8")
        manifest = json.loads((ROOT / "data/pinterest_manifest.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(sum(1 for item in manifest["items"] if item.get("category") == "Twinkle Toes"), 20)
        self.assertIn('data/shoe_intelligence.json', ui)
        self.assertIn("Size not stated — verify before buying", ui)
        self.assertIn("item.size_status===\"size_11_12_or_wide\"", ui)

    def test_css_keeps_carousels_and_shared_bag_card_language(self):
        css = (ROOT / "vintage_bag_radar.css").read_text(encoding="utf-8")
        for text in (".ar-bag-carousel", ".ar-bag-featured", ".ar-bag-guide-searches", ".ar-shoes-on", "#arShoeRadar"):
            self.assertIn(text, css)


if __name__ == "__main__":
    unittest.main()
