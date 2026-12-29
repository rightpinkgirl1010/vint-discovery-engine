import pathlib
import unittest


class CollectorSyntaxTests(unittest.TestCase):
    def test_collector_is_valid_python_after_stage_changes(self):
        source = pathlib.Path(__file__).resolve().parent.parent / "collector.py"
        compile(source.read_text(encoding="utf-8"), str(source), "exec")

    def test_dedicated_match_stage_is_present_and_skips_marketplace_collection(self):
        source = (pathlib.Path(__file__).resolve().parent.parent / "collector.py").read_text(encoding="utf-8")
        self.assertIn('if STAGE == "match":', source)
        self.assertIn("Pinterest-only mode:", source)
        self.assertIn('if STAGE in {"marketplace", "match"}:', source)


if __name__ == "__main__":
    unittest.main()
