import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


class ShoeRadarTests(unittest.TestCase):
    def test_tab_and_data_are_wired(self):
        ui = (ROOT / "vintage_bag_radar.js").read_text(encoding="utf-8")
        for text in ('data-radar-tab="shoes"', "data/shoe_guide.json", "attic-radar-shoe-likes-v1"):
            self.assertIn(text, ui)
        brands = json.loads((ROOT / "data/shoe_guide.json").read_text(encoding="utf-8"))["brands"]
        self.assertTrue(all(b["low"] < b["high"] and b["size"] for b in brands))
