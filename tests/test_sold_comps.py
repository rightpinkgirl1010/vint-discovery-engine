import sys
from pathlib import Path
import unittest

# Ensure repository root is importable when running unittest directly.
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sold_comps import (  # noqa: E402
    compute_price_bands,
    confidence_label_for_sample_size,
    normalize_sold_prices,
    parse_sold_price,
    suggest_negotiation_target,
)


class TestParseSoldPrice(unittest.TestCase):
    def test_numeric_inputs(self):
        self.assertEqual(parse_sold_price(120), 120.0)
        self.assertEqual(parse_sold_price(49.995), 50.0)
        self.assertIsNone(parse_sold_price(0))
        self.assertEqual(parse_sold_price(0, allow_zero=True), 0.0)
        self.assertIsNone(parse_sold_price(-15))
        self.assertIsNone(parse_sold_price(float("nan")))
        self.assertIsNone(parse_sold_price(float("inf")))
        self.assertIsNone(parse_sold_price(True))

    def test_currency_and_formatting_strings(self):
        self.assertEqual(parse_sold_price("$1,250.00"), 1250.0)
        self.assertEqual(parse_sold_price("Sold for $89.50 OBO"), 89.5)
        self.assertEqual(parse_sold_price("1.250,50 EUR"), 1250.5)
        self.assertEqual(parse_sold_price("45,75"), 45.75)
        self.assertEqual(parse_sold_price("£120"), 120.0)
        self.assertEqual(parse_sold_price("$1,500"), 1500.0)

    def test_ranges_and_invalid_strings(self):
        self.assertEqual(parse_sold_price("$80 - $100"), 90.0)
        self.assertEqual(parse_sold_price("40 to 60 USD"), 50.0)
        self.assertIsNone(parse_sold_price(""))
        self.assertIsNone(parse_sold_price("   "))
        self.assertIsNone(parse_sold_price("N/A"))
        self.assertIsNone(parse_sold_price("free"))
        self.assertEqual(parse_sold_price("Free", allow_zero=True), 0.0)
        self.assertIsNone(parse_sold_price("-$20"))

    def test_normalize_sold_prices_filters_invalid(self):
        raw = ["$40", None, "bad", 60, "0", "$80.25 OBO"]
        self.assertEqual(normalize_sold_prices(raw), [40.0, 60.0, 80.25])
        self.assertEqual(normalize_sold_prices(raw, allow_zero=True), [40.0, 60.0, 0.0, 80.25])


class TestPriceBands(unittest.TestCase):
    def test_empty_comps(self):
        bands = compute_price_bands([None, "N/A", ""])
        self.assertEqual(bands.count, 0)
        self.assertIsNone(bands.min_price)
        self.assertIsNone(bands.p25)
        self.assertIsNone(bands.median)
        self.assertIsNone(bands.p75)
        self.assertIsNone(bands.max_price)
        self.assertIsNone(bands.iqr)
        self.assertEqual(bands.confidence, "none")

    def test_single_comp(self):
        bands = compute_price_bands(["$100"])
        self.assertEqual(bands.count, 1)
        self.assertEqual(bands.p25, 100.0)
        self.assertEqual(bands.median, 100.0)
        self.assertEqual(bands.p75, 100.0)
        self.assertEqual(bands.iqr, 0.0)
        self.assertEqual(bands.confidence, "low")

    def test_multiple_comps_percentiles_and_confidence(self):
        bands = compute_price_bands(["$100", "$50", "$75", "$125", "$150"])
        self.assertEqual(bands.count, 5)
        self.assertEqual(bands.min_price, 50.0)
        self.assertEqual(bands.p25, 75.0)
        self.assertEqual(bands.median, 100.0)
        self.assertEqual(bands.p75, 125.0)
        self.assertEqual(bands.max_price, 150.0)
        self.assertEqual(bands.iqr, 50.0)
        self.assertEqual(bands.confidence, "medium")

    def test_confidence_thresholds(self):
        self.assertEqual(confidence_label_for_sample_size(0), "none")
        self.assertEqual(confidence_label_for_sample_size(2), "low")
        self.assertEqual(confidence_label_for_sample_size(3), "medium")
        self.assertEqual(confidence_label_for_sample_size(7), "medium")
        self.assertEqual(confidence_label_for_sample_size(8), "high")


class TestSuggestNegotiationTarget(unittest.TestCase):
    def test_invalid_asking_price(self):
        target = suggest_negotiation_target("TBD", [50, 75, 100])
        self.assertIsNone(target.asking_price)
        self.assertIsNone(target.target_price)
        self.assertEqual(target.market_position, "unknown")

    def test_no_comps_uses_default_discount(self):
        target = suggest_negotiation_target("$200", [], default_discount_pct=15.0)
        self.assertEqual(target.asking_price, 200.0)
        self.assertEqual(target.target_price, 170.0)
        self.assertEqual(target.discount_amount, 30.0)
        self.assertEqual(target.discount_pct, 15.0)
        self.assertEqual(target.confidence, "none")

    def test_below_market_no_discount(self):
        target = suggest_negotiation_target(70, [50, 75, 100, 125, 150])
        self.assertEqual(target.market_position, "below_market")
        self.assertEqual(target.target_price, 70.0)
        self.assertEqual(target.discount_amount, 0.0)
        self.assertEqual(target.discount_pct, 0.0)

    def test_at_market_gentle_discount(self):
        target = suggest_negotiation_target(95, [50, 75, 100, 125, 150])
        self.assertEqual(target.market_position, "at_market")
        self.assertEqual(target.target_price, 85.0)
        self.assertEqual(target.discount_amount, 10.0)
        self.assertEqual(target.discount_pct, 10.53)

    def test_above_market_targets_median(self):
        target = suggest_negotiation_target(120, [50, 75, 100, 125, 150])
        self.assertEqual(target.market_position, "above_market")
        self.assertEqual(target.target_price, 100.0)
        self.assertEqual(target.discount_amount, 20.0)
        self.assertEqual(target.discount_pct, 16.67)

    def test_well_above_market_respects_max_discount_cap(self):
        comps = [50, 60, 70, 80, 90, 100, 110, 120]  # high confidence (n=8)
        target = suggest_negotiation_target(300, comps, max_discount_pct=40.0)
        self.assertEqual(target.market_position, "well_above_market")
        self.assertEqual(target.confidence, "high")
        self.assertEqual(target.target_price, 180.0)
        self.assertEqual(target.discount_amount, 120.0)
        self.assertEqual(target.discount_pct, 40.0)


if __name__ == "__main__":
    unittest.main()
