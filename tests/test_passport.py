import pathlib
import unittest
from unittest import mock

import pin_kinds

ROOT = pathlib.Path(__file__).resolve().parent.parent


class PassportTests(unittest.TestCase):
    def test_unlabeled_pins_get_a_section_and_type(self):
        from matching import pin_type
        model, util = mock.Mock(), mock.Mock()
        util.cos_sim.return_value.argmax.return_value.tolist.return_value = [1]
        pins = [{"src": "Pins/Outfits_web/a.jpg", "section": "", "title": "a", "img": 0},
                {"src": "b", "section": "Bags Baby", "title": "b", "img": 0}]
        self.assertEqual(pin_kinds.apply(model, pins, {}, util), {"Pins/Outfits_web/a.jpg": 1})
        self.assertEqual((pins[0]["section"], pin_type(pins[0])), ("Twinkle Toes", "shoe"))

    def test_page_and_worker_are_wired(self):
        self.assertIn('src="passport.js"', (ROOT / "index.html").read_text(encoding="utf-8"))
        self.assertIn('"/api/closet"', (ROOT / "worker.js").read_text(encoding="utf-8"))
