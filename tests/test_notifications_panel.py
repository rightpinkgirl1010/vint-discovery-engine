"""Regression tests for conservative notification qualification."""

from pathlib import Path
import shutil
import subprocess
import unittest


ROOT = Path(__file__).resolve().parent.parent


class NotificationEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (ROOT / "notifications_panel.js").read_text(encoding="utf-8")

    def test_pinterest_alert_requires_explicit_qualified_non_reused_match(self):
        self.assertIn("pm.qualified_visual_match !== true", self.source)
        self.assertIn("pm.image_reuse_warning === true", self.source)
        self.assertIn("item.qualified_visual_match === true", self.source)
        self.assertIn("item.image_reuse_warning !== true", self.source)

    def test_opportunity_alert_requires_verified_sold_comps(self):
        self.assertIn("signals.deal_confidence !== 'verified_sold_comps'", self.source)
        self.assertIn("signals.verified_deal_score", self.source)

    def test_notifications_panel_javascript_parses(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js is not installed in this test environment")
        result = subprocess.run(
            [node, "--check", str(ROOT / "notifications_panel.js")],
            capture_output=True,
            text=True,
            check=False,
            timeout=20,
        )
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)


if __name__ == "__main__":
    unittest.main()
