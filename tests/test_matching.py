import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from matching import calibrated_similarity, item_type, pin_type, rank_pin_matches


class MatchingTests(unittest.TestCase):
    def test_board_sections_never_define_item_type(self):
        self.assertEqual(item_type({"title": "Vintage look", "section": "On Top"}), "unknown")
        self.assertEqual(item_type({"title": "Vintage look", "section": "Bottom Bitches"}), "unknown")
        self.assertEqual(item_type({"title": "Vintage look", "board": "Bags Baby"}), "unknown")

    def test_local_pin_filename_can_define_item_type(self):
        pin = {"title": "Fur Lined Long Coat", "section": "On Top"}
        self.assertEqual(item_type(pin), "outerwear")

    def test_shirt_dress_is_a_dress_not_a_shirt(self):
        listing = {"title": "Vintage 1970s Handmade Red Blue Tan Stripe Knit Shirt Dress"}
        self.assertEqual(item_type(listing), "dress")
        self.assertEqual(item_type({"title": "Vintage men's white dress shirt"}), "shirt")

    def test_outerwear_subtypes_share_a_reference_family(self):
        self.assertEqual(item_type({"title": "Vintage fur lined long coat"}), "outerwear")
        self.assertEqual(item_type({"title": "Oversized brown leather jacket"}), "outerwear")
        self.assertEqual(item_type({"title": "Brown cable knit sweater"}), "knitwear")

    def test_compound_and_plural_item_names_are_normalized(self):
        self.assertEqual(item_type({"title": "Black ShoulderBag"}), "handbag")
        self.assertEqual(item_type({"title": "Denim PufferCoat"}), "outerwear")
        self.assertEqual(item_type({"title": "Low rise boot cut jeans"}), "pants")
        self.assertEqual(item_type({"title": "O-ring shoulder strap bag"}), "handbag")
        self.assertEqual(item_type({"title": "Vegan leather wristlet"}), "handbag")

    def test_common_apparel_terms_are_typed_for_matching(self):
        self.assertEqual(item_type({"title": "Edwardian cotton petticoat"}), "skirt")
        self.assertEqual(item_type({"title": "Short-sleeve sweatshirt"}), "hoodie")
        self.assertEqual(item_type({"title": "Rugby stripe button-down"}), "shirt")
        self.assertEqual(item_type({"title": "Mexican suede poncho"}), "outerwear")
        self.assertEqual(item_type({"title": "Military coveralls"}), "jumpsuit")
        self.assertEqual(item_type({"title": "Herringbone suit"}), "suit")
        self.assertEqual(item_type({"title": "Royale Flat - Taupe Grey"}), "shoe")

    def test_only_unambiguous_reference_sections_supply_missing_type(self):
        self.assertEqual(pin_type({"title": "Coach Ergo", "section": "bags-baby"}), "handbag")
        self.assertEqual(pin_type({"title": "Vintage look", "section": "On Top"}), "unknown")

    def test_faux_leather_is_not_misread_as_real_leather(self):
        from matching import _MATERIAL_PATTERNS, _extract
        self.assertEqual(_extract({"title": "Vegan leather bag"}, _MATERIAL_PATTERNS), {"faux leather"})

    def test_section_label_cannot_make_shirt_dress_match_coat(self):
        listing = {"title": "Vintage 1970s Handmade Red Blue Tan Stripe Knit Shirt Dress"}
        pin = {"title": "Fur Lined Long Coat", "section": "On Top"}
        self.assertLessEqual(calibrated_similarity(.98, listing, pin), .25)
        self.assertEqual(rank_pin_matches([.98], [pin], listing=listing), [])

    def test_unconfirmed_fallback_can_show_closest_pin_without_claiming_a_match(self):
        result = rank_pin_matches(
            [0.19], [{"src": "Pins/reference.jpg", "title": "Vintage reference"}],
            listing=None,
        )
        self.assertEqual(len(result), 1)
        self.assertFalse(result[0]["qualified_visual_match"])
        self.assertEqual(result[0]["match_reason"], "Image resemblance · listing details unavailable")

    def test_color_material_and_silhouette_are_separately_reported(self):
        listing = {"title": "Red oversized chunky knit wool sweater"}
        pin = {"title": "Red oversized chunky knit wool sweater"}
        result = rank_pin_matches([.75], [{"src": "pin", **pin}], listing=listing)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["evidence"]["color"], "match")
        self.assertEqual(result[0]["evidence"]["material"], "match")
        self.assertEqual(result[0]["evidence"]["silhouette"], "match")

    def test_camel_case_reference_titles_reveal_color_material_and_silhouette(self):
        listing = {"title": "Black leather oversized jacket"}
        pin = {"title": "AltBlackLeatherOversizeJacket"}
        result = rank_pin_matches([.78], [{"src": "pin", **pin}], listing=listing)
        self.assertEqual(item_type(pin), "outerwear")
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["evidence"]["color"], "match")
        self.assertEqual(result[0]["evidence"]["material"], "match")
        self.assertEqual(result[0]["evidence"]["silhouette"], "match")
        self.assertTrue(result[0]["qualified_visual_match"])

    def test_pattern_overlap_is_visual_corroboration(self):
        listing = {"title": "Vintage red plaid wool skirt"}
        pin = {"title": "Red tartan wool skirt"}
        result = rank_pin_matches([.72], [{"src": "pin", **pin}], listing=listing)
        self.assertEqual(result[0]["evidence"]["pattern"], "match")
        self.assertTrue(result[0]["qualified_visual_match"])

    def test_pattern_conflicts_reduce_similarity(self):
        listing = {"title": "Vintage red plaid wool skirt"}
        pin = {"title": "Blue floral cotton skirt"}
        evidence_score = calibrated_similarity(.90, listing, pin)
        self.assertLess(evidence_score, .50)

    def test_structured_color_and_material_fields_are_used(self):
        listing = {"title": "Vintage sweater", "color": "red", "material": "wool"}
        pin = {"title": "Vintage sweater", "color": "blue", "material": "cotton"}
        result = rank_pin_matches([.90], [{"src": "pin", **pin}], listing=listing)
        self.assertEqual(result[0]["evidence"]["color"], "conflict")
        self.assertEqual(result[0]["evidence"]["material"], "conflict")

    def test_color_and_material_conflicts_reduce_score(self):
        listing = {"title": "Red leather fitted jacket"}
        pin = {"title": "Blue wool oversized jacket"}
        score = calibrated_similarity(.90, listing, pin)
        self.assertLess(score, .62)

    def test_unknown_visual_attributes_cannot_create_high_confidence(self):
        listing = {"title": "Vintage handbag"}
        pin = {"title": "Vintage handbag"}
        self.assertLessEqual(calibrated_similarity(.99, listing, pin), .62)
        self.assertFalse(rank_pin_matches([.99], [{"src": "pin", **pin}], listing=listing)[0]["qualified_visual_match"])

    def test_model_and_brand_evidence_gets_high_confidence_when_visuals_agree(self):
        listing = {"title": "Coach Soho brown leather shoulder bag", "brand": "Coach", "model": "Soho"}
        pin = {"title": "Coach Soho brown leather shoulder bag", "brand": "Coach", "model": "Soho"}
        self.assertGreaterEqual(calibrated_similarity(.91, listing, pin), .90)

    def test_generic_shared_material_does_not_prove_same_model(self):
        listing = {"title": "Coach brown leather shoulder bag", "brand": "Coach"}
        pin = {"title": "Coach tan leather hobo bag", "brand": "Coach"}
        result = rank_pin_matches([.90], [{"src": "pin", **pin}], listing=listing)
        self.assertFalse(result[0]["same_model_evidence"])

    def test_different_brands_are_secondary_not_identity(self):
        listing = {"title": "Michael Kors brown leather shoulder bag", "brand": "Michael Kors"}
        pin = {"title": "Coach brown leather shoulder bag", "brand": "Coach"}
        self.assertLess(calibrated_similarity(.99, listing, pin), .90)

    def test_cross_category_match_is_suppressed(self):
        listing = {"title": "Brown leather shoulder bag"}
        pin = {"title": "Brown leather wide leg pants", "section": "Bottom Bitches"}
        self.assertLessEqual(calibrated_similarity(.99, listing, pin), .25)

    def test_ranker_hides_cross_category_reference_cards(self):
        listing = {"title": "Brown leather shoulder bag"}
        pins = [{"src": "pants", "title": "Brown wide leg pants", "section": "Bottom Bitches"}]
        self.assertEqual(rank_pin_matches([.99], pins, listing=listing), [])

    def test_exact_photo_is_warning_not_proof(self):
        result = rank_pin_matches([.99], [{"src": "same", "title": "Brown bag"}],
                                  listing={"title": "Brown bag"}, exact_indices={0})
        self.assertLessEqual(result[0]["sim"], .60)
        self.assertTrue(result[0]["image_reuse_warning"])


    def test_excluded_brands_never_produce_pinterest_matches(self):
        from matching import calibrated_similarity
        listing = {"title": "Akademiks denim jeans", "brand": "Akademiks"}
        allowed_pin = {"src": "pin", "title": "Blue denim jeans"}
        self.assertEqual(calibrated_similarity(.95, listing, allowed_pin), 0.0)
        self.assertEqual(rank_pin_matches([.99], [allowed_pin], listing=listing), [])

        allowed_listing = {"title": "Blue denim jeans", "brand": "Vintage"}
        excluded_pin = {"src": "pin", "title": "Sean John denim jeans", "brand": "Sean John"}
        self.assertEqual(calibrated_similarity(.95, allowed_listing, excluded_pin), 0.0)
        self.assertEqual(rank_pin_matches([.99], [excluded_pin], listing=allowed_listing), [])

    def test_handles_missing_fields_none_pin_nan_score_and_non_http_url(self):
        self.assertEqual(item_type({}), "unknown")
        self.assertEqual(item_type(None), "unknown")
        self.assertEqual(calibrated_similarity(float("nan"), {}, {}), 0.0)
        unlisted = rank_pin_matches([float("nan")], [{"src": "nan-pin", "title": "Vintage dress", "url": "ftp" + "://testsite/pin"}], listing=None)
        self.assertEqual(len(unlisted), 1)
        self.assertEqual(unlisted[0]["raw_sim"], 0.0)
        self.assertEqual(unlisted[0]["sim"], 0.0)
        self.assertEqual(unlisted[0]["url"], "")
        pins = [None, {"src": "pin-1", "title": "Blue dress", "url": "javascript:alert(1)"}, {"src": "pin-2", "title": "Blue dress"}]
        result = rank_pin_matches([0.90, 0.85, 0.80], pins, listing={"title": "Blue dress"})
        self.assertEqual([item["src"] for item in result], ["pin-1", "pin-2"])
        self.assertEqual(result[0]["url"], "")
        self.assertEqual(result[1]["url"], "")

    def test_record_text_strips_urls_before_extracting_type_or_color(self):
        from matching import _COLOR_PATTERNS, _extract, _record_text
        record = {"title": "Vintage piece", "description": "http" + "s://testsite/red-leather-coat"}
        text = _record_text(record)
        self.assertNotIn("http" + "s://", text)
        self.assertNotIn("coat", text)
        self.assertNotIn("red", text)
        self.assertEqual(item_type(record), "unknown")
        self.assertEqual(_extract(record, _COLOR_PATTERNS), set())

    def test_list_format_localized_aspects_support_brand_and_model_identity(self):
        from matching import _field
        listing = {"title": "Brown leather shoulder bag", "localizedAspects": [{"name": "Brand", "value": "Coach"}, {"name": "Model", "value": "Soho"}]}
        pin = {"title": "Brown leather shoulder bag", "localizedAspects": [{"name": "Brand", "value": "Coach"}, {"name": "Model", "value": "Soho"}]}
        self.assertEqual(_field(listing, ("brand",)), "coach")
        self.assertEqual(_field(listing, ("model",)), "soho")
        result = rank_pin_matches([0.90], [{"src": "pin", **pin}], listing=listing)
        self.assertEqual(len(result), 1)
        self.assertTrue(result[0]["same_model_evidence"])
        self.assertTrue(result[0]["score_breakdown"]["identity_bonus"])

    def test_new_material_and_compound_synonyms(self):
        from matching import _MATERIAL_PATTERNS, _extract
        self.assertEqual(_extract({"title": "White linen dress"}, _MATERIAL_PATTERNS), {"linen"})
        self.assertEqual(_extract({"title": "Sheer chiffon blouse"}, _MATERIAL_PATTERNS), {"chiffon"})
        self.assertEqual(_extract({"title": "Red plaid flannel shirt"}, _MATERIAL_PATTERNS), {"flannel"})
        self.assertEqual(item_type({"title": "Brown leather crossbodybag"}), "handbag")
        self.assertEqual(item_type({"title": "Black suede chelseaboot"}), "shoe")
        self.assertEqual(item_type({"title": "Denim miniskirt"}), "skirt")

    def test_rank_pin_matches_reports_score_breakdown_and_corroboration_count(self):
        listing = {"title": "Red wool oversized sweater"}
        pin = {"src": "pin", "title": "Red wool oversized sweater"}
        result = rank_pin_matches([0.80], [pin], listing=listing)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["corroboration_count"], 3)
        breakdown = result[0]["score_breakdown"]
        self.assertEqual(breakdown["corroboration_count"], 3)
        self.assertIn("base_visual", breakdown)
        self.assertIn("identity_bonus", breakdown)
        self.assertIn("brand_conflict", breakdown)
        self.assertIn("cap_applied", breakdown)
        self.assertFalse(breakdown["brand_conflict"])

    def test_one_shared_attribute_is_not_a_qualified_visual_match(self):
        listing = {"title": "Red leather shoulder bag"}
        pin = {"title": "Red canvas shoulder bag"}
        result = rank_pin_matches([.60], [{"src": "pin", **pin}], listing=listing)
        self.assertEqual(result[0]["evidence"]["color"], "match")
        self.assertEqual(result[0]["corroboration_count"], 1)
        self.assertFalse(result[0]["qualified_visual_match"])

    def test_one_attribute_with_strong_visual_similarity_can_qualify(self):
        listing = {"title": "Red leather shoulder bag"}
        pin = {"title": "Red canvas shoulder bag"}
        result = rank_pin_matches([.65], [{"src": "pin", **pin}], listing=listing)
        self.assertEqual(result[0]["corroboration_count"], 1)
        self.assertTrue(result[0]["qualified_visual_match"])

    def test_two_independent_attributes_can_qualify_a_visual_match(self):
        listing = {"title": "Red leather shoulder bag"}
        pin = {"title": "Red leather hobo bag"}
        result = rank_pin_matches([.78], [{"src": "pin", **pin}], listing=listing)
        self.assertGreaterEqual(result[0]["corroboration_count"], 2)
        self.assertTrue(result[0]["qualified_visual_match"])

    def test_brand_conflict_blocks_qualified_visual_match(self):
        listing = {"title": "Red leather shoulder bag", "brand": "Coach"}
        pin = {"title": "Red leather shoulder bag", "brand": "Dooney"}
        result = rank_pin_matches([.99], [{"src": "pin", **pin}], listing=listing)
        self.assertFalse(result[0]["qualified_visual_match"])

    def test_exact_photo_reuse_never_qualifies_even_with_identity_metadata(self):
        listing = {"title": "Coach Soho brown leather bag", "brand": "Coach", "model": "Soho"}
        pin = {"src": "same", "title": "Coach Soho brown leather bag", "brand": "Coach", "model": "Soho"}
        result = rank_pin_matches([.99], [pin], listing=listing, exact_indices={0})
        self.assertTrue(result[0]["image_reuse_warning"])
        self.assertFalse(result[0]["qualified_visual_match"])


    def test_auxiliary_visual_signal_breaks_equal_model_ties_without_replacing_model(self):
        listing = {"title": "Black leather handbag"}
        pins = [
            {"src": "pin-a", "title": "Black leather handbag"},
            {"src": "pin-b", "title": "Black leather handbag"},
        ]
        result = rank_pin_matches(
            [0.70, 0.70], pins, listing=listing,
            auxiliary_scores=[0.10, 0.90],
        )
        self.assertEqual([item["src"] for item in result], ["pin-b", "pin-a"])
        self.assertEqual(result[0]["raw_sim"], 0.70)
        self.assertEqual(result[0]["auxiliary_visual_similarity"], 0.90)
        self.assertEqual(result[0]["score_breakdown"]["primary_model_similarity"], 0.70)
        self.assertEqual(result[0]["score_breakdown"]["visual_fusion"],
                         "90% primary image model + 10% color/edge")

    def test_auxiliary_score_breaks_equal_fused_score_toward_higher_similarity(self):
        pins = [{"src": "lower-aux"}, {"src": "higher-aux"}]
        result = rank_pin_matches(
            [0.70, 0.611111], pins, listing=None,
            auxiliary_scores=[0.10, 0.90],
        )
        self.assertEqual(result[0]["src"], "higher-aux")


if __name__ == "__main__":
    unittest.main()
