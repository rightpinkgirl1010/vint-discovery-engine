import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PhaseThreeOperationsTests(unittest.TestCase):
    def read(self, path):
        return (ROOT / path).read_text(encoding="utf-8")

    def test_source_intelligence_is_mounted_and_reads_published_source_history(self):
        html = self.read("index.html")
        js = self.read("source_intelligence.js")
        self.assertIn('id="sourceIntelligenceDashboard"', html)
        self.assertIn('src="source_intelligence.js"', html)
        for field in ("discovered_count", "retained_unverified_count", "excluded_count", "last_success", "checked"):
            self.assertIn(field, js)
        for control in ('id="siSearch"', 'id="siStatus"', 'id="siCategory"', 'id="siSort"'):
            self.assertIn(control, js)

    def test_collector_workbench_uses_official_actions_pages_and_existing_hunt_studio(self):
        html = self.read("index.html")
        js = self.read("collector_workbench.js")
        self.assertIn("Collector’s Workbench", js)
        self.assertIn('src="collector_workbench.js"', html)
        self.assertIn("/actions/workflows/collect.yml", js)
        self.assertIn("/actions/workflows/match-pinterest.yml", js)
        self.assertIn("marketplace_hunt_studio.js", js)
        self.assertIn("cannot dispatch authenticated GitHub Actions jobs itself", js)
        self.assertIn("official workflow page", js)

    def test_operational_assets_are_copied_in_all_collection_checkpoints(self):
        workflow = self.read(".github/workflows/collect.yml")
        self.assertEqual(workflow.count("deal_intel.js source_intelligence.js collector_workbench.js phase3_operations.css radar.js face-off.js price-watch.js attic_radar_trunk.js; do"), 4)
        self.assertEqual(workflow.count("cp -r index.html map.html privacy.html radar.html face-off.html price-watch.html"), 4)
        self.assertEqual(workflow.count("marketplace_hunt_studio.js marketplace_hunt_studio.css"), 4)
        for path in ('"source_intelligence.js"', '"collector_workbench.js"', '"phase3_operations.css"', '"radar.js"', '"face-off.js"', '"price-watch.js"', '"attic_radar_trunk.js"'):
            self.assertIn(path, workflow)

    def test_ci_checks_new_modules_and_docs_preserve_manual_vs_automated_distinction(self):
        workflow = self.read(".github/workflows/feature-tests.yml")
        self.assertIn("node --check source_intelligence.js", workflow)
        self.assertIn("node --check collector_workbench.js", workflow)
        self.assertIn("Phase 3", self.read("docs/PHASE-3-OPERATIONS.md"))
        self.assertIn("manual", self.read("docs/PHASE-3-OPERATIONS.md").lower())


if __name__ == "__main__":
    unittest.main()
