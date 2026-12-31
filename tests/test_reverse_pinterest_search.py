import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class ReversePinterestSearchUiTests(unittest.TestCase):
    def test_reference_cards_offer_reverse_search(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn('data-ref-search=', html)
        self.assertIn("Find listings like this", html)
        self.assertIn("data-ref-label=", html)

    def test_reverse_search_uses_exact_qualified_matches_only(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn("r.src===activePinSrc&&r.qualified_visual_match===true&&!r.image_reuse_warning", html)
        self.assertIn("pinSim(b)-pinSim(a)", html)
        self.assertIn("Clear reference filter", html)

    def test_reverse_search_does_not_change_qualification_or_ranking_weights(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn("activePinSrc?filtered.filter", html)
        self.assertIn("qualified_visual_match===true", html)
        self.assertIn("activePinSrc='';activePinLabel=''", html)


if __name__ == "__main__":
    unittest.main()
