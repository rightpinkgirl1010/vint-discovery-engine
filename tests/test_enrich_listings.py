"""Unit tests for enrich_listings.py."""

from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import enrich_listings

SAMPLE_URL = (
    "https://shopthevintagepoint.com/products/"
    "vintage-90s-black-patchwork-leather-bomber-jacket"
)


class TestEnrichListings(unittest.TestCase):
    def test_enriches_listing_and_preserves_id_and_url_verbatim(self):
        original = {
            "id": "f|5aa50ce97b86fe67",
            "url": f"{SAMPLE_URL}?ref=abc&x=1#top",
            "title": "Lot of 6 vintage leather jackets US 10.5",
            "description": "Moving sale, make an offer.",
            "price": "120.00",
            "age_days": 40,
            "platform": "The Vintage Point",
        }
        snapshot = copy.deepcopy(original)

        enriched = enrich_listings.enrich_listing(original)

        self.assertEqual(original, snapshot)
        self.assertEqual(enriched["id"], original["id"])
        self.assertEqual(enriched["url"], original["url"])
        self.assertEqual(enriched["platform"], "The Vintage Point")
        self.assertIn("signals", enriched)
        self.assertTrue(enriched["signals"]["is_bulk_lot"])
        self.assertEqual(enriched["signals"]["estimated_item_count"], 6)
        self.assertEqual(enriched["signals"]["price_per_item"], 20.0)
        self.assertIn("US 10.5", enriched["signals"]["shoe_sizes"])
        self.assertIn("moving_sale", enriched["signals"]["negotiation_signals"])
        self.assertIn("long_listed", enriched["signals"]["negotiation_signals"])
        self.assertGreater(enriched["signals"]["opportunity_score"], 0)

    def test_handles_missing_fields_and_non_dict_entries(self):
        minimal = {}
        enriched_minimal = enrich_listings.enrich_listing(minimal)
        self.assertNotIn("id", enriched_minimal)
        self.assertNotIn("url", enriched_minimal)
        self.assertIn("signals", enriched_minimal)
        self.assertEqual(enriched_minimal["signals"]["opportunity_score"], 0)
        self.assertIsNone(enriched_minimal["signals"]["price_per_item"])

        self.assertEqual(enrich_listings.enrich_listing("not-a-dict"), "not-a-dict")
        self.assertIsNone(enrich_listings.enrich_listing(None))

    def test_analyzer_mutation_cannot_change_id_or_url(self):
        def mutating_analyzer(item: dict) -> dict:
            item["id"] = "tampered-id"
            item["url"] = "tampered-url"
            return {"opportunity_score": 42}

        original = {
            "id": "orig-123",
            "url": f"{SAMPLE_URL}?a=1&b=2",
            "title": "Vintage tee",
        }
        enriched = enrich_listings.enrich_listing(original, analyzer=mutating_analyzer)
        self.assertEqual(enriched["id"], "orig-123")
        self.assertEqual(enriched["url"], f"{SAMPLE_URL}?a=1&b=2")
        self.assertEqual(enriched["signals"], {"opportunity_score": 42})

    def test_analyzer_unavailable_and_exception_handled_safely(self):
        original = {"id": "a1", "url": SAMPLE_URL, "title": "Jacket"}

        unavailable = enrich_listings.enrich_listing(original, analyzer=None)
        self.assertTrue(unavailable["signals"]["unavailable"])
        self.assertEqual(unavailable["signals"]["deal_confidence"], "insufficient_signal_data")
        self.assertEqual(unavailable["signals"]["fit_score"], 0)
        self.assertEqual(unavailable["id"], "a1")
        self.assertEqual(unavailable["url"], SAMPLE_URL)

        def boom(_: dict) -> dict:
            raise RuntimeError("boom")

        failed = enrich_listings.enrich_listing(original, analyzer=boom)
        self.assertEqual(failed["signals"]["error"], "signal_analysis_failed")
        self.assertEqual(failed["id"], "a1")
        self.assertEqual(failed["url"], SAMPLE_URL)

    def test_enrich_payload_orders_local_events_when_planner_present(self):
        payload = {
            "updated": "2026-12-29T06:10:03Z",
            "listings": [
                {
                    "id": "item-1",
                    "url": SAMPLE_URL,
                    "title": "Single denim jacket",
                    "price": "45.00",
                }
            ],
            "sales": [
                {"name": "Farther", "latitude": 39.4500, "longitude": -77.4105},
                {"name": "Closer", "latitude": 39.4200, "longitude": -77.4105},
                {"name": "NoCoords"},
            ],
        }
        original_snapshot = copy.deepcopy(payload)

        enriched = enrich_listings.enrich_payload(
            payload,
            origin=(39.4143, -77.4105),
            max_miles=25.0,
        )

        self.assertEqual(payload, original_snapshot)
        self.assertEqual(enriched["updated"], "2026-12-29T06:10:03Z")
        self.assertEqual(len(enriched["sales"]), 3)
        self.assertEqual(
            [stop["name"] for stop in enriched["routed_sales"]],
            ["Closer", "Farther"],
        )
        self.assertIn("leg_miles", enriched["routed_sales"][0])
        self.assertIn("cumulative_miles", enriched["routed_sales"][0])

    def test_enrich_payload_runs_standalone_without_route_planner(self):
        payload = {
            "listings": [{"id": "x", "url": SAMPLE_URL, "title": "Boots"}],
            "sales": [{"name": "Sale A", "latitude": 39.42, "longitude": -77.41}],
        }
        enriched = enrich_listings.enrich_payload(payload, planner=None)
        self.assertEqual(enriched["listings"][0]["id"], "x")
        self.assertIn("signals", enriched["listings"][0])
        self.assertNotIn("routed_sales", enriched)

    def test_enrich_payload_handles_bare_list_and_invalid_input(self):
        bare = enrich_listings.enrich_payload([{"id": "b1", "url": SAMPLE_URL}])
        self.assertEqual(len(bare["listings"]), 1)
        self.assertEqual(bare["listings"][0]["id"], "b1")

        bad = enrich_listings.enrich_payload("unexpected")
        self.assertEqual(bad, {"listings": []})

    def test_file_round_trip_and_cli(self):
        payload = {
            "listings": [
                {
                    "id": "cli-1",
                    "url": f"{SAMPLE_URL}?foo=bar",
                    "title": "Estate cleanout bundle of 4 shirts",
                    "price": "40",
                }
            ],
            "sales": [],
        }
        with tempfile.TemporaryDirectory() as tmpdir:
            src = Path(tmpdir) / "listings.json"
            dst = Path(tmpdir) / "enriched.json"
            src.write_text(json.dumps(payload), encoding="utf-8")

            exit_code = enrich_listings.main(
                ["--input", str(src), "--output", str(dst)]
            )
            self.assertEqual(exit_code, 0)

            out = json.loads(dst.read_text(encoding="utf-8"))
            self.assertEqual(out["listings"][0]["id"], "cli-1")
            self.assertEqual(out["listings"][0]["url"], f"{SAMPLE_URL}?foo=bar")
            self.assertTrue(out["listings"][0]["signals"]["is_bulk_lot"])

    def test_guarded_imports_default_to_none_when_missing(self):
        real_import = __import__

        def fake_import(name, *args, **kwargs):
            if name in ("listing_signals", "route_planner"):
                raise ImportError(f"Simulated missing module: {name}")
            return real_import(name, *args, **kwargs)

        with mock.patch("builtins.__import__", side_effect=fake_import):
            code = Path(enrich_listings.__file__).read_text(encoding="utf-8")
            namespace: dict = {}
            exec(compile(code, enrich_listings.__file__, "exec"), namespace)
            self.assertIsNone(namespace["_analyze_listing_signals"])
            self.assertIsNone(namespace["_plan_weekend_route"])


if __name__ == "__main__":
    unittest.main()
