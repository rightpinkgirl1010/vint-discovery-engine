import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class ModelRecognitionUiTests(unittest.TestCase):
    def test_map_loads_model_recognition_after_visual_discovery_lab(self):
        html = (ROOT / "map.html").read_text(encoding="utf-8")
        self.assertIn('<script src="model_recognition.js" defer></script>', html)
        self.assertLess(html.index("visual_discovery_lab.js"), html.index("model_recognition.js"))

    def test_collection_builds_snapshot_and_publishes_script(self):
        workflow = (ROOT / ".github" / "workflows" / "collect.yml").read_text(encoding="utf-8")
        self.assertIn("python -u model_recognition.py", workflow)
        self.assertIn("model_recognition.js", workflow)

    def test_feature_workflow_checks_python_and_javascript(self):
        workflow = (ROOT / ".github" / "workflows" / "feature-tests.yml").read_text(encoding="utf-8")
        self.assertIn("model_recognition.py", workflow)
        self.assertIn("node --check model_recognition.js", workflow)

    def test_ui_does_not_claim_image_based_or_authenticity_recognition(self):
        source = (ROOT / "model_recognition.js").read_text(encoding="utf-8")
        self.assertIn("text-evidence recognition, not image recognition", source)
        self.assertIn("does not prove the item is authentic", source)


if __name__ == "__main__":
    unittest.main()
