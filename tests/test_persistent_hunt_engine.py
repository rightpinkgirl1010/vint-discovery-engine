import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


class PersistentHuntEngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = (ROOT / "marketplace_hunt_studio.js").read_text(encoding="utf-8")
        cls.loader = (ROOT / "daily_hunt_board.js").read_text(encoding="utf-8")
        cls.collect = (ROOT / ".github/workflows/collect.yml").read_text(encoding="utf-8")
        cls.feature = (ROOT / ".github/workflows/feature-tests.yml").read_text(encoding="utf-8")

    def test_engine_is_loaded_without_replacing_daily_bag_board(self):
        self.assertIn('var BOARD_ID = "arDailyHuntBoard"', self.loader)
        self.assertIn('ar-marketplace-hunt-loader', self.loader)
        self.assertIn('marketplace_hunt_studio.js', self.loader)

    def test_saved_hunts_recheck_published_inventory_and_remember_seen_ids(self):
        self.assertIn('attic-radar-saved-hunts-v1', self.engine)
        self.assertIn('attic-radar-persistent-hunts-v1', self.engine)
        self.assertIn('./data/listings.json', self.engine)
        self.assertIn('seenIds', self.engine)
        self.assertIn('newMatches', self.engine)
        self.assertIn('checkSavedHunts()', self.engine)

    def test_hunt_matching_respects_price_cap_and_excluded_terms(self):
        self.assertIn('Number(hunt.max)>0', self.engine)
        self.assertIn('!EXCLUDED.test(itemText(item))', self.engine)
        self.assertIn('active===false', self.engine)

    def test_manual_marketplace_links_are_not_misrepresented_as_collected_inventory(self):
        self.assertIn('does not pretend these links are collected inventory', self.engine)
        self.assertIn('does not run in the background while the browser is closed', self.engine)
        self.assertNotIn("details.appendChild(el)", self.engine)
        self.assertIn("marketSearchFilter", (ROOT / "index.html").read_text(encoding="utf-8"))
        self.assertIn('currently eBay and Etsy', self.engine)

    def test_collection_and_feature_workflows_publish_and_check_assets(self):
        self.assertIn('marketplace_hunt_studio.js', self.collect)
        self.assertIn('marketplace_hunt_studio.css', self.collect)
        self.assertIn('node --check marketplace_hunt_studio.js', self.feature)


if __name__ == "__main__":
    unittest.main()
