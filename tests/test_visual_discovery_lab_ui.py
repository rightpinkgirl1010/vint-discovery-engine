import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


class VisualDiscoveryLabUiTests(unittest.TestCase):
    def test_map_loads_the_visual_discovery_lab_script(self):
        html = (ROOT / "map.html").read_text(encoding="utf-8")
        self.assertIn('<script src="visual_discovery_lab.js" defer></script>', html)

    def test_collection_workflow_publishes_the_lab_script(self):
        workflow = (ROOT / ".github" / "workflows" / "collect.yml").read_text(encoding="utf-8")
        self.assertIn('"visual_discovery_lab.js"', workflow)
        self.assertGreaterEqual(workflow.count("visual_discovery_lab.js"), 5)

    def test_feature_workflow_checks_lab_javascript_syntax(self):
        workflow = (ROOT / ".github" / "workflows" / "feature-tests.yml").read_text(encoding="utf-8")
        self.assertIn("node --check visual_discovery_lab.js", workflow)

    def test_public_visual_results_do_not_embed_private_reference_paths(self):
        source = (ROOT / "visual_discovery_lab.js").read_text(encoding="utf-8")
        self.assertIn("pinVisualTags", source)
        self.assertIn("pinArchetypeMatches", source)
        self.assertIn("qualified Pinterest match(es) recorded separately", source)
        self.assertNotIn("reference_image", source)
        self.assertNotIn("reference_title", source)


if __name__ == "__main__":
    unittest.main()
