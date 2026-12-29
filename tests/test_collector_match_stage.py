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
        self.assertIn("on:\n  schedule:", workflow)
        self.assertIn("  workflow_dispatch:", workflow)
        self.assertNotIn("  push:", workflow)
        self.assertIn("        ref: main", workflow)
        source = (pathlib.Path(__file__).resolve().parent.parent / "collector.py").read_text(encoding="utf-8")
        self.assertIn('_pin_match_batch_limit = int(os.environ.get("PIN_MATCH_BATCH_LIMIT", "240").strip() or "240")', source)
        self.assertIn("MATCH_LIMIT = min(max(1, _pin_match_batch_limit), 1000)", source)
        self.assertIn('PIN_MATCH_BATCH_LIMIT: "1000"', workflow)
        self.assertIn("id: match", workflow)
        self.assertIn("steps.match.outputs.failed == 'true'", workflow)
        self.assertIn("secrets.PINTREST_API_KEY_TOKEN", workflow)
        self.assertIn("secrets.PINTEREST_API_KEY_TOKEN", workflow)
        self.assertIn('"pinterest/api.py"', (pathlib.Path(__file__).resolve().parent.parent /
                                              ".github" / "workflows" / "collect.yml").read_text(encoding="utf-8"))


    def test_map_uses_persisted_geocoded_sale_events_after_raw_sources(self):
        root = pathlib.Path(__file__).resolve().parent.parent
        map_source = (root / "map.html").read_text(encoding="utf-8")
        collector = (root / "collector.py").read_text(encoding="utf-8")
        workflow = (root / ".github" / "workflows" / "collect.yml").read_text(encoding="utf-8")

        self.assertIn("./data/geocoded_sales.json", map_source)
        self.assertIn("Array.isArray(geocoded.events)", map_source)
        self.assertIn("unique.set(key,{...prior,...x})", map_source)
        self.assertIn('load_sale_event_rows("data/local_sales.json")', collector)
        self.assertIn('save_geocoded_sale_events(sale_events, path="data/geocoded_sales.json", updated=NOW)', collector)
        self.assertIn("Persist geocoded sale locations to main", workflow)
        self.assertIn("cp data/geocoded_sales.json", workflow)
        research_at = workflow.index("Enrich marketplace checkpoint with historical and public research")
        persist_at = workflow.index("Persist geocoded sale locations to main")
        cache_at = workflow.index("Keep these listings for the next run")
        final_deploy_at = workflow.rindex("uses: actions/deploy-pages@v5")
        self.assertLess(research_at, persist_at)
        self.assertLess(persist_at, cache_at)
        self.assertLess(cache_at, final_deploy_at)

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
        self.assertIn('"pick_snapshot.py"', collect)
        self.assertIn("Match the remaining Pinterest listing photos", collect)
        self.assertIn("COLLECT_STAGE=match python -u collector.py", collect)
        self.assertIn('PIN_MATCH_BATCH_LIMIT: "1000"', collect)
        self.assertIn("Persist Pinterest matching progress to main", collect)
        self.assertIn("steps.pinterest_match.outputs.failed == 'true'", collect)
        self.assertLess(collect.index("Match the remaining Pinterest listing photos"),
                        collect.index("Enrich marketplace checkpoint with historical and public research"))
        self.assertLess(collect.index("Match the remaining Pinterest listing photos"),
                        collect.index("Keep these listings for the next run"))
        self.assertIn("  workflow_dispatch:", static_deploy)
        self.assertNotIn("  push:", static_deploy)
        self.assertIn("pick_snapshot.py", static_deploy)

    def test_qualified_matches_publish_before_slow_research_enrichment(self):
        root = pathlib.Path(__file__).resolve().parent.parent
        workflow = (root / ".github" / "workflows" / "collect.yml").read_text(encoding="utf-8")
        match_at = workflow.index("Match the remaining Pinterest listing photos")
        deploy_at = workflow.index("Deploy qualified-match checkpoint")
        research_at = workflow.index("Enrich marketplace checkpoint with historical and public research")
        self.assertLess(match_at, deploy_at)
        self.assertLess(deploy_at, research_at)
        self.assertEqual(workflow.count("Enrich marketplace checkpoint with historical and public research"), 1)

    def test_marketplace_expansion_counts_any_successful_authorized_marketplace(self):
        root = pathlib.Path(__file__).resolve().parent.parent
        collector = (root / "collector.py").read_text(encoding="utf-8")
        self.assertIn('depop_status.get("status") in {"ok", "partial"}', collector)
        self.assertIn('any(item.get("status") in {"ok", "partial"} for item in marketplace_status)', collector)

    def test_collector_handles_invalid_batch_limit_and_geocoding_failure(self):
        root = pathlib.Path(__file__).resolve().parent.parent
        collector = (root / "collector.py").read_text(encoding="utf-8")
        self.assertIn('except (TypeError, ValueError):\n    _pin_match_batch_limit = 240', collector)
        self.assertIn('::warning::Sale event geocoding/enrichment unavailable:', collector)
        self.assertIn('sale_events = list(event_by_id.values())', collector)

    def test_collection_installs_browser_for_depop_and_frontend_smoke_tests(self):
        root = pathlib.Path(__file__).resolve().parent.parent
        collect = (root / ".github" / "workflows" / "collect.yml").read_text(encoding="utf-8")
        self.assertIn("pip install playwright", collect)
        self.assertIn("python -m playwright install --with-deps chromium", collect)


if __name__ == "__main__":
    unittest.main()
