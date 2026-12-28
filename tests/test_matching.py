import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from matching import rank_pin_matches


PINS = [
    {"src": "Pins/bags-baby/a.jpg", "url": "", "board": "bags-baby"},
    {"src": "Pins/Twinkle Toes/b.jpg", "url": "", "board": "Twinkle Toes"},
    {"src": "Pins/On-Top/c.jpg", "url": "", "board": "On-Top"},
]


class MatchingTests(unittest.TestCase):
    def test_sorted_multiple_matches_and_board_names(self):
        matches = rank_pin_matches([0.81, 0.95, 0.90], PINS)
        self.assertEqual([m["board"] for m in matches],
                         ["Twinkle Toes", "On-Top", "bags-baby"])

    def test_threshold_inclusive(self):
        self.assertEqual(len(rank_pin_matches([0.74, 0.739, 0.9], PINS)), 2)

    def test_limit_and_empty(self):
        self.assertEqual(len(rank_pin_matches([.99, .98, .97], PINS, limit=2)), 2)
        self.assertEqual(rank_pin_matches([.5, .4, .3], PINS), [])


if __name__ == "__main__":
    unittest.main()
