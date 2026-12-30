"""Tests for Pinterest-led handbag discovery and observed price history."""
import datetime as dt
import json
import pathlib
import unittest

from build_bag_intelligence import build_payload, identify_brand, pinterest_style_context


class BagIntelligenceTests(unittest.TestCase):
    def setUp(self):
        self.now = dt.datetime(2026, 12, 30, 12, 0, tzinfo=dt.timezone.utc)
        self.research = {
            "research_updated": "2026-12-30",
            "pinterest_profile": {"board": "Bags Baby", "search_terms": ["vintage chocolate brown leather shoulder bag"]},
            "price_guides": [
                {"brand": "Furla", "tier": "accessible Italian designer",
                 "target_buy_usd": [40, 100], "typical_reference_usd": [40, 160],
                 "confidence": "medium", "sources": []}
            ],
            "accessible_labels": [],
            "discovery_labels": [
                {"brand": "Furla", "tier": "under-the-radar", "target_buy_usd": [40, 100],
                 "confidence": "low", "sources": [], "queries": ["Furla vintage bag"]},
                {"brand": "Bueno", "tier": "accessible label", "target_buy_usd": [25, 60],
                 "confidence": "low", "priority_class": "accessible", "sources": [], "queries": ["Bueno vintage bag"]},
                {"brand": "Rosetti", "tier": "accessible mall-era label", "target_buy_usd": [15, 35],
                 "confidence": "medium", "priority_class": "accessible", "sources": [], "queries": ["Rosetti vintage bag"]}
            ],
            "style_price_guides": [
                {"id": "unbranded_leather", "label": "Unbranded vintage leather shoulder / hobo",
                 "target_buy_usd": [25, 60], "confidence": "medium", "evidence_type": "sold examples"},
                {"id": "unbranded_hobo", "label": "Unbranded fabric / unknown-material hobo or shoulder bag",
                 "target_buy_usd": [20, 50], "confidence": "low", "evidence_type": "current RSS asking prices"}
            ],
        }
        self.manifest = {
            "items": [
                {"category": "Bags Baby", "file": "bags-baby/Coach-Ali-Legacy-Brown.jpg", "id": "pin-1"},
                {"category": "Twinkle Toes", "file": "Twinkle Toes/Boot.jpg", "id": "pin-2"},
            ]
        }
        self.listings = {
            "updated": "2026-12-30T11:00:00Z",
            "sources": [
                {"name": "Quirky Finds — Vintage Leather Purses", "status": "ok", "count": 10, "active_count": 10},
                {"name": "eBay", "status": "not_configured", "count": 0,
                 "message": "Missing official API credentials"}
            ],
            "listings": [
                {
                    "id": "bag-1", "title": "Vintage Furla Chocolate Brown Leather Hobo Shoulder Bag",
                    "price": "75.00", "price_currency": "USD", "image": "https://img.test/furla.jpg",
                    "url": "https://shop.test/furla", "source": "Quirky Finds", "active": True,
                    "checked": "2026-12-30T11:00:00Z",
                    "pinMatches": [
                        {"section": "Bags Baby", "title": "Chocolate brown leather hobo", "sim": 0.82,
                         "qualified_visual_match": True, "image_reuse_warning": False},
                        {"section": "Bags Baby", "title": "reused match", "sim": 0.99,
                         "qualified_visual_match": True, "image_reuse_warning": True},
                        {"section": "Bags Baby", "title": "unqualified match", "sim": 0.99,
                         "qualified_visual_match": False, "image_reuse_warning": False},
                    ],
                },
                {
                    "id": "bag-2", "title": "Vintage Coach Leather Shoulder Purse",
                    "price": "50", "price_currency": "USD", "image": "https://img.test/coach.jpg",
                    "url": "https://shop.test/coach", "source": "Shop", "active": False,
                },
                {
                    "id": "jeans-1", "title": "Vintage baggy jeans", "price": "30",
                    "image": "https://img.test/jeans.jpg", "url": "https://shop.test/jeans", "active": True,
                },
                {
                    "id": "bag-3", "title": "Vintage Etro Paisley Leather Purse",
                    "price": "80", "price_currency": "EUR", "image": "https://img.test/etro.jpg",
                    "url": "https://shop.test/etro", "active": True,
                },
                {
                    "id": "bag-4", "title": "Vintage Furla leather purse",
                    "price": "75", "image": "https://img.test/furla-unknown-currency.jpg",
                    "url": "https://shop.test/furla-unknown-currency", "active": True,
                },
            ],
        }

    def test_only_active_image_backed_usd_bag_listings_are_included(self):
        payload, history = build_payload(
            self.listings, self.manifest, self.research, {"items": {}}, self.now
        )
        ids = {row["id"] for row in payload["tracked_listings"]}
        self.assertEqual(ids, {"bag-1"})
        self.assertEqual(payload["summary"]["active_bag_listings"], 1)
        self.assertEqual(payload["featured_today"]["id"], payload["daily_picks"][0]["id"])
        self.assertEqual(payload["discovery_labels"][0]["active_listing_count"], 1)
        self.assertEqual(payload["discovery_labels"][0]["current_listings"][0]["id"], "bag-1")

    def test_daily_rank_prefers_designer_brand_inside_the_same_buy_band(self):
        celine = {
            "id": "celine-1", "title": "Celine Boogie Brown Leather Shoulder Bag",
            "price": "150", "price_currency": "USD", "image": "https://img.test/celine.jpg",
            "url": "https://shop.test/celine", "active": True,
            "pinMatches": [{"section": "Bags Baby", "title": "Celine brown shoulder bag", "sim": 0.82,
                            "qualified_visual_match": True, "image_reuse_warning": False}],
        }
        rosetti = {
            "id": "rosetti-1", "title": "Rosetti Brown Leather Hobo Shoulder Bag",
            "price": "25", "price_currency": "USD", "image": "https://img.test/rosetti.jpg",
            "url": "https://shop.test/rosetti", "active": True,
            "pinMatches": [{"section": "Bags Baby", "title": "Brown slouchy shoulder bag", "sim": 0.99,
                            "qualified_visual_match": True, "image_reuse_warning": False}],
        }
        # Both examples must be compared inside a researched buy band.
        # The production research file classifies Celine as a designer brand;
        # include that guide in this focused ranking fixture as well.
        research = {
            **self.research,
            "price_guides": self.research["price_guides"] + [{
                "brand": "Celine",
                "tier": "designer watch",
                "target_buy_usd": [100, 200],
                "confidence": "medium",
                "priority_class": "designer",
            }],
        }
        payload, _ = build_payload(
            {**self.listings, "listings": [celine, rosetti]},
            self.manifest, research, {"items": {}}, self.now
        )
        self.assertEqual(payload["featured_today"]["id"], "celine-1")
        self.assertEqual(payload["featured_today"]["brand_priority"], 2)

    def test_daily_rank_prioritizes_buy_band_over_expensive_visual_match(self):
        expensive = {
            "id": "dior-1", "title": "Vintage Dior Black Leather Shoulder Bag",
            "price": "1000", "price_currency": "USD", "image": "https://img.test/dior.jpg",
            "url": "https://shop.test/dior", "source": "Specialist Feed", "active": True,
            "pinMatches": [
                {"section": "Bags Baby", "title": "Black Dior shoulder bag", "sim": 0.98,
                 "qualified_visual_match": True, "image_reuse_warning": False}
            ],
        }
        listings = {**self.listings, "listings": [self.listings["listings"][0], expensive]}
        payload, _ = build_payload(listings, self.manifest, self.research, {"items": {}}, self.now)
        self.assertEqual(payload["featured_today"]["id"], "bag-1")

    def test_generic_source_category_does_not_hide_a_bag_title(self):
        row = dict(self.listings["listings"][0], category="other")
        payload, _ = build_payload(
            {**self.listings, "listings": [row]}, self.manifest, self.research, {"items": {}}, self.now
        )
        self.assertEqual(payload["summary"]["active_bag_listings"], 1)

    def test_pinterest_fit_uses_only_qualified_non_reused_bags_baby_matches(self):
        payload, _ = build_payload(
            self.listings, self.manifest, self.research, {"items": {}}, self.now
        )
        item = payload["tracked_listings"][0]
        self.assertEqual(item["pinterest_match_count"], 1)
        self.assertEqual(item["pinterest_top_similarity"], 0.82)
        self.assertEqual(item["pinterest_reference_title"], "Chocolate brown leather hobo")

    def test_price_history_records_first_observation_then_only_change_or_daily_refresh(self):
        payload, history = build_payload(
            self.listings, self.manifest, self.research, {"items": {}}, self.now
        )
        trail = history["items"]["bag-1"]
        self.assertEqual(len(trail), 1)
        self.assertEqual(trail[0]["price"], 75.0)

        payload2, history2 = build_payload(
            self.listings, self.manifest, self.research, history,
            self.now + dt.timedelta(hours=2)
        )
        self.assertEqual(len(history2["items"]["bag-1"]), 1)

        changed = {**self.listings, "listings": [dict(self.listings["listings"][0], price="60.00")]}
        payload3, history3 = build_payload(
            changed, self.manifest, self.research, history2,
            self.now + dt.timedelta(hours=3)
        )
        self.assertEqual(len(history3["items"]["bag-1"]), 2)
        self.assertEqual(payload3["tracked_listings"][0]["price_drop_percent"], 20.0)

    def test_unbranded_leather_bag_gets_a_style_based_buy_range(self):
        row = {
            "id": "unbranded-1", "title": "Vintage unbranded brown leather hobo shoulder bag",
            "price": "45", "price_currency": "USD", "image": "https://img.test/unbranded.jpg",
            "url": "https://shop.test/unbranded", "active": True,
        }
        payload, _ = build_payload(
            {**self.listings, "listings": [row]}, self.manifest, self.research, {"items": {}}, self.now
        )
        item = payload["tracked_listings"][0]
        self.assertEqual(item["price_target_usd"], [25, 60])
        self.assertEqual(item["price_guide_label"], "Unbranded vintage leather shoulder / hobo")
        self.assertEqual(item["price_guide_confidence"], "medium")

    def test_discovery_label_price_guide_applies_to_live_brand_listing(self):
        row = {
            "id": "bueno-1", "title": "Vintage Y2K Style Bueno Cognac Brown Multi-Zip Crossbody Messenger Bag",
            "price": "48", "price_currency": "USD", "image": "https://img.test/bueno.jpg",
            "url": "https://shop.test/bueno", "active": True,
        }
        payload, _ = build_payload(
            {**self.listings, "listings": [row]}, self.manifest, self.research, {"items": {}}, self.now
        )
        item = payload["tracked_listings"][0]
        self.assertEqual(item["brand"], "Bueno")
        self.assertEqual(item["price_target_usd"], [25, 60])
        self.assertEqual(item["price_guide_label"], "Bueno")

    def test_unknown_material_hobo_gets_a_cautious_style_range(self):
        row = {
            "id": "hobo-1", "title": "Vintage Y2K Charcoal Grey Ruched Hobo Bag",
            "price": "42", "price_currency": "USD", "image": "https://img.test/hobo.jpg",
            "url": "https://shop.test/hobo", "active": True,
        }
        payload, _ = build_payload(
            {**self.listings, "listings": [row]}, self.manifest, self.research, {"items": {}}, self.now
        )
        item = payload["tracked_listings"][0]
        self.assertEqual(item["price_target_usd"], [20, 50])
        self.assertEqual(item["price_guide_label"], "Unbranded fabric / unknown-material hobo or shoulder bag")

    def test_known_brand_price_guide_overrides_generic_material_guide(self):
        payload, _ = build_payload(
            self.listings, self.manifest, self.research, {"items": {}}, self.now
        )
        item = next(row for row in payload["tracked_listings"] if row["id"] == "bag-1")
        self.assertEqual(item["price_target_usd"], [40, 100])
        self.assertEqual(item["price_guide_label"], "Furla")

    def test_researched_buy_band_is_not_mislabeled_as_a_verified_bargain(self):
        payload, _ = build_payload(
            self.listings, self.manifest, self.research, {"items": {}}, self.now
        )
        item = payload["tracked_listings"][0]
        self.assertEqual(item["price_position"], "within_researched_buy_band")
        self.assertNotIn("deal_score", item)
        self.assertNotIn("verified_bargain", item)

    def test_only_bags_baby_reference_images_are_exposed(self):
        payload, _ = build_payload(
            self.listings, self.manifest, self.research, {"items": {}}, self.now
        )
        self.assertEqual(payload["summary"]["pinterest_bag_references"], 1)
        self.assertEqual(payload["pinterest_references"][0]["board"], "Bags Baby")

    def test_research_and_sources_include_bag_specific_search_and_trial_feed_coverage(self):
        root = pathlib.Path(__file__).resolve().parent.parent
        research = json.loads((root / "data" / "bag_research.json").read_text(encoding="utf-8"))
        sources = json.loads((root / "sources.json").read_text(encoding="utf-8"))
        terms = [term.casefold() for term in sources["ebay"]["queries"] + sources["ebay"]["priority_queries"]]
        self.assertEqual(sources["ebay"]["priority_searches_per_run"], 6)
        self.assertEqual(sources["ebay"]["max_searches_per_run"], 2)
        self.assertEqual(sources["ebay"]["max_total_searches_per_run"], 8)
        self.assertGreater(len(sources["ebay"]["priority_queries"]), 100)
        for term in ("vintage furla leather shoulder bag", "vintage etro paisley bag",
                     "celine boogie bag vintage", "ysl muse bag vintage",
                     "vintage pierced leather shoulder bag",
                     "marc jacobs blake multi pocket bag vintage",
                     "chloe bay bag vintage leather",
                     "alexander wang rocco studded bag",
                     "coach soho vintage leather shoulder bag",
                     "black dior shoulder bag contrast stitching",
                     "brighton taylor masterpiece handbag",
                     "hobo international vintage leather shoulder bag",
                     "unbranded vintage brown leather shoulder bag",
                     "mandarina duck vintage y2k multipocket crossbody",
                     "francesco biasia vintage leather hobo",
                     "botkier trigger vintage leather satchel",
                     "elliott lucca vintage leather hobo",
                     "hayden harnett lorca turn lock handbag",
                     "baby phat vintage y2k studded handbag",
                     "foley corinna jet set bag vintage",
                     "l.a.m.b. alchemy handbag vintage",
                     "fossil vintage leather handbag 75082",
                     "patricia nash vintage tooled leather shoulder bag",
                     "tignanello vintage leather hobo purse",
                     "gryson olivia vintage leather handbag"):
            self.assertIn(term, terms)
        feed_names = {feed["name"] for feed in sources["feeds"]}
        self.assertIn("Lucille Golden Vintage — Designer Handbags", feed_names)
        self.assertIn("Foundry Vintage — Designer Bags Under $400", feed_names)
        self.assertIn("FashioNica — Designer Bag Price Drops", feed_names)
        self.assertIn("Foundry Vintage — Vintage Handbags", feed_names)
        self.assertIn("Boardwalk Vintage — Bags", feed_names)
        self.assertIn("Madge's Hatbox — Vintage Handbag Arrivals", feed_names)
        self.assertIn("The Lovely Boutique Market — Handbags", feed_names)
        self.assertIn("Harlequin Market — Vintage Designer Bags", feed_names)
        self.assertTrue(all(feed.get("trial") for feed in sources["feeds"]
                            if feed["name"] in {
                                "Lucille Golden Vintage — Designer Handbags",
                                "Foundry Vintage — Designer Bags Under $400",
                                "Foundry Vintage — Vintage Handbags",
                                "FashioNica — Designer Bag Price Drops",
                                "Boardwalk Vintage — Bags",
                                "Madge's Hatbox — Vintage Handbag Arrivals",
                                "The Lovely Boutique Market — Handbags",
                                "Harlequin Market — Vintage Designer Bags"}))
        guide_names = {guide["brand"] for guide in research["price_guides"]}
        for brand in ("Celine", "Marc Jacobs", "Chloe", "Alexander Wang",
                      "Coach", "Dior", "Brighton", "HOBO International", "Rosetti",
                      "B. Makowsky", "Francesco Biasia", "Mandarina Duck", "Lancel",
                      "Coccinelle", "Botkier", "Etienne Aigner", "Bally",
                      "Elliott Lucca", "Hayden Harnett", "Baby Phat",
                      "Foley + Corinna", "L.A.M.B.", "Fossil",
                      "Patricia Nash", "Tignanello"):
            self.assertIn(brand, guide_names)

    def test_overlooked_y2k_brands_are_recognized_from_listing_titles(self):
        self.assertEqual(identify_brand("Vintage Elliott Lucca woven leather hobo"), "Elliott Lucca")
        self.assertEqual(identify_brand("Hayden Harnett Lorca turn lock handbag"), "Hayden Harnett")
        self.assertEqual(identify_brand("Vintage Baby Phat studded Y2K purse"), "Baby Phat")
        self.assertEqual(identify_brand("Foley + Corinna Jet Set leather bag"), "Foley + Corinna")
        self.assertEqual(identify_brand("L.A.M.B. Alchemy handbag"), "L.A.M.B.")
        self.assertEqual(identify_brand("Patricia Nash vintage tooled leather shoulder bag"), "Patricia Nash")
        self.assertEqual(identify_brand("Gryson Olivia vintage leather handbag"), "Gryson")

    def test_full_pinterest_style_context_drives_bag_searches(self):
        manifest = {"items": [
            {"id": "outfit-1", "category": "Outfits", "file": "Outfits_web/pinterest_100000001.jpg"},
            {"id": "top-1", "category": "On Top", "file": "On Top/Black-Velvet-Top.jpg"},
            {"id": "bottom-1", "category": "Bottom Bitches", "file": "Bottom Bitches/Leather-Skirt.jpg"},
            {"id": "bag-1", "category": "Bags Baby", "file": "bags-baby/Coach-Ali.jpg"},
        ]}
        archetypes = [{
            "id": "style-1", "section": "Outfits", "label": "whimsigoth black leather",
            "vibe": "whimsigoth", "reference_count": 240,
            "colors": ["black"], "materials": ["leather"],
            "silhouettes": ["slouchy"], "details": ["buckle"], "bag_shapes": ["east-west"], "styles": ["y2k"],
        }]
        refs, profile, terms = pinterest_style_context(manifest, archetypes)
        self.assertEqual(profile["style_reference_count"], 3)
        self.assertEqual(len(refs), 3)
        self.assertIn("vintage whimsigoth leather shoulder bag", terms)
        self.assertIn("vintage black leather shoulder bag", terms)
        self.assertIn("vintage slouchy leather hobo bag", terms)
        self.assertIn("vintage east-west leather handbag", terms)
        self.assertEqual(profile["style_archetypes"][0]["reference_count"], 240)

    def test_bag_payload_exposes_separate_pinterest_style_references(self):
        manifest = {"items": [
            {"id": "outfit-1", "category": "Outfits", "file": "Outfits_web/pinterest_100000001.jpg"},
            {"id": "bag-1", "category": "Bags Baby", "file": "bags-baby/Coach-Ali.jpg"},
        ]}
        listings = {**self.listings, "shop_all": {"pinterest_archetypes": [{
            "vibe": "dark romantic", "reference_count": 200, "colors": ["burgundy"],
            "materials": ["suede"], "silhouettes": ["slouchy"], "details": ["chain hardware"], "bag_shapes": ["crescent"],
            "styles": ["goth"],
        }]}}
        payload, _ = build_payload(listings, manifest, self.research, {"items": {}}, self.now)
        self.assertEqual(len(payload["pinterest_style_references"]), 1)
        self.assertEqual(payload["pinterest_style_references"][0]["category"], "Outfits")
        self.assertIn("vintage dark romantic leather shoulder bag", payload["search_terms"])
        self.assertIn("vintage burgundy suede shoulder bag", payload["search_terms"])
        self.assertIn("vintage crescent suede handbag", payload["search_terms"])

    def test_source_coverage_exposes_ebay_api_readiness(self):
        payload, _ = build_payload(self.listings, self.manifest, self.research, {"items": {}}, self.now)
        ebay = next(row for row in payload["source_coverage"] if row["name"] == "eBay")
        self.assertEqual(ebay["status"], "not_configured")
        self.assertEqual(ebay["active_count"], 0)

    def test_price_history_does_not_mark_missing_listings_as_sold(self):
        prior = {"items": {"bag-1": [{"observed_at": "2026-12-29T12:00:00Z", "price": 75, "currency": "USD"}]}}
        empty = {**self.listings, "listings": []}
        payload, history = build_payload(empty, self.manifest, self.research, prior, self.now)
        self.assertEqual(payload["summary"]["active_bag_listings"], 0)
        self.assertEqual(history["items"]["bag-1"][0]["price"], 75)
        self.assertEqual(len(history["items"]["bag-1"]), 1)


if __name__ == "__main__":
    unittest.main()
