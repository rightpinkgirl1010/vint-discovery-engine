import pathlib
import unittest


class CollectorSyntaxTests(unittest.TestCase):
    def test_collector_is_valid_python_after_stage_changes(self):
        source = pathlib.Path(__file__).resolve().parent.parent / "collector.py"
        compile(source.read_text(encoding="utf-8"), str(source), "exec")

    def test_matching_workflow_writes_only_named_outputs_to_github_output(self):
        workflow = (pathlib.Path(__file__).resolve().parent.parent /
                    ".github" / "workflows" / "match-pinterest.yml").read_text(encoding="utf-8")
        self.assertNotIn('python - <<\'PY\' >> "$GITHUB_OUTPUT"', workflow)
        self.assertIn('Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8")', workflow)
        self.assertIn('output.write(f"should_run={should_run_value}\\n")', workflow)
        self.assertIn('print(f"Photo listings: {photo_count}")', workflow)
        self.assertIn("on:\n  push:", workflow)
        self.assertIn("  schedule:", workflow)
        self.assertIn("  workflow_dispatch:", workflow)
        self.assertIn("  push:\n    branches: [main]", workflow)
        self.assertIn('      - ".github/workflows/match-pinterest.yml"', workflow)
        self.assertIn("        ref: main", workflow)
        source = (pathlib.Path(__file__).resolve().parent.parent / "collector.py").read_text(encoding="utf-8")
        self.assertIn('MATCH_LIMIT = min(max(1, int(os.environ.get("PIN_MATCH_BATCH_LIMIT", "240"))), 1000)', source)
        self.assertIn('PIN_MATCH_BATCH_LIMIT: "1000"', workflow)


    def test_dedicated_match_stage_is_present_and_skips_marketplace_collection(self):
        source = (pathlib.Path(__file__).resolve().parent.parent / "collector.py").read_text(encoding="utf-8")
        self.assertIn('if STAGE == "match":', source)
        self.assertIn("Pinterest-only mode:", source)
        self.assertIn('if STAGE in {"marketplace", "match"}:', source)

    def test_marketplace_stage_skips_slow_reference_photo_downloads(self):
        source = (pathlib.Path(__file__).resolve().parent.parent / "collector.py").read_text(encoding="utf-8")
        self.assertIn('pins = [] if STAGE == "marketplace" else load_pins()', source)
        self.assertIn('prior_pin_progress.get("reference_key") if STAGE == "marketplace" else None', source)

    def test_only_collection_pipeline_auto_publishes_site_updates(self):
        root = pathlib.Path(__file__).resolve().parent.parent
        collect = (root / ".github" / "workflows" / "collect.yml").read_text(encoding="utf-8")
        static_deploy = (root / ".github" / "workflows" / "deploy-pages.yml").read_text(encoding="utf-8")
        self.assertIn('"index.html"', collect)
        self.assertIn('"map.html"', collect)
        self.assertIn('"privacy.html"', collect)
        self.assertIn("  actions: write", collect)
        self.assertIn("Queue Pinterest matching for the latest saved listings", collect)
        self.assertIn("gh workflow run match-pinterest.yml --ref main", collect)
        self.assertIn("  workflow_dispatch:", static_deploy)
        self.assertNotIn("  push:", static_deploy)


if __name__ == "__main__":
    unittest.main()
