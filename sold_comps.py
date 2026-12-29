"""Standalone, zero-dependency helper for vintage sold-listing price comps.

Provides utilities to:
1. Parse and normalize messy sold-listing price strings or numbers.
2. Compute median / p25 / p75 sold price bands and a sample-size confidence label.
3. Suggest a negotiation target price and discount percentage against an asking price.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
import math
import re
from typing import Iterable, Optional, Sequence, Union

PriceInput = Union[str, int, float, None]

_CURRENCY_SYMBOL_RE = re.compile(r"[$€£¥]")
_NOISE_WORDS_RE = re.compile(
    r"(?i)(?:\b(?:usd|eur|gbp|cad|aud|jpy|chf|us|ca|au|sold|for|asking|obo|or best offer|each|ea\.?|approx\.?)\b|[~+])"
)
_NUMBER_TOKEN_RE = re.compile(r"-?\d[\d.,\s]*\d|-?\d")
_RANGE_SPLIT_RE = re.compile(r"\s*(?:-|–|—|\bto\b)\s*", re.IGNORECASE)


def _round_money(value: float) -> float:
    """Round a finite float to 2 decimal places using standard half-up rounding."""
    return float(Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


@dataclass(frozen=True)
class PriceBands:
    """Summary statistics and confidence label for comparable sold prices."""

    count: int
    min_price: Optional[float]
    p25: Optional[float]
    median: Optional[float]
    p75: Optional[float]
    max_price: Optional[float]
    iqr: Optional[float]
    confidence: str


@dataclass(frozen=True)
class NegotiationTarget:
    """Suggested negotiation target derived from asking price and sold comps."""

    asking_price: Optional[float]
    target_price: Optional[float]
    discount_amount: Optional[float]
    discount_pct: Optional[float]
    market_position: str
    confidence: str
    rationale: str


def _parse_numeric_token(token: str) -> Optional[float]:
    """Parse a single numeric token supporting US and EU thousands/decimal separators."""
    cleaned = token.strip().replace(" ", "")
    if not cleaned:
        return None

    has_comma = "," in cleaned
    has_dot = "." in cleaned

    if has_comma and has_dot:
        # The separator appearing last is treated as the decimal separator.
        if cleaned.rfind(",") > cleaned.rfind("."):
            cleaned = cleaned.replace(".", "").replace(",", ".")
        else:
            cleaned = cleaned.replace(",", "")
    elif has_comma:
        parts = cleaned.split(",")
        # e.g. "1,250" or "1,250,000" -> thousands separator
        if len(parts) > 2 or (len(parts) == 2 and len(parts[1]) == 3 and parts[0].lstrip("-").isdigit()):
            cleaned = cleaned.replace(",", "")
        else:
            # e.g. "45,50" -> decimal comma
            cleaned = cleaned.replace(",", ".")
    elif has_dot:
        parts = cleaned.split(".")
        # e.g. "1.250.000" -> thousands separator
        if len(parts) > 2:
            cleaned = cleaned.replace(".", "")

    try:
        value = float(cleaned)
    except ValueError:
        return None

    if not math.isfinite(value):
        return None
    return value


def parse_sold_price(value: PriceInput, *, allow_zero: bool = False) -> Optional[float]:
    """Parse and normalize a sold listing price into a float rounded to 2 decimals.

    Handles currency symbols/codes (e.g. ``$``, ``€``, ``USD``), commas, whitespace,
    trailing qualifiers (e.g. ``"Sold $125.00 OBO"``), European decimal formatting
    (e.g. ``"1.250,50 EUR"``), and ranges (e.g. ``"$80 - $100"`` -> midpoint ``90.0``).

    Returns ``None`` for missing, unparseable, non-finite, negative, or (unless
    ``allow_zero=True``) zero values.
    """
    if value is None or isinstance(value, bool):
        return None

    if isinstance(value, (int, float)):
        num = float(value)
        if not math.isfinite(num):
            return None
        if num < 0 or (num == 0 and not allow_zero):
            return None
        return _round_money(num)

    if not isinstance(value, str):
        return None

    text = value.strip()
    if not text:
        return None

    # Ignore common "free" listings unless zero prices are explicitly allowed.
    if re.fullmatch(r"(?i)free", text):
        return 0.0 if allow_zero else None

    # Remove currency symbols without inserting spaces so "-$20" stays "-20".
    stripped = _CURRENCY_SYMBOL_RE.sub("", text)
    stripped = _NOISE_WORDS_RE.sub(" ", stripped).strip()
    if not stripped:
        return None

    # Handle explicit price ranges (e.g. "$40 - $60" or "40 to 60") using midpoint.
    range_parts = _RANGE_SPLIT_RE.split(stripped)
    if len(range_parts) == 2 and all(part.strip() for part in range_parts):
        left_match = _NUMBER_TOKEN_RE.search(range_parts[0])
        right_match = _NUMBER_TOKEN_RE.search(range_parts[1])
        if left_match and right_match:
            left = _parse_numeric_token(left_match.group(0))
            right = _parse_numeric_token(right_match.group(0))
            if left is not None and right is not None and left >= 0 and right >= 0:
                midpoint = (left + right) / 2.0
                if midpoint == 0 and not allow_zero:
                    return None
                return _round_money(midpoint)

    match = _NUMBER_TOKEN_RE.search(stripped)
    if not match:
        return None

    parsed = _parse_numeric_token(match.group(0))
    if parsed is None or parsed < 0 or (parsed == 0 and not allow_zero):
        return None
    return _round_money(parsed)


def normalize_sold_prices(
    raw_prices: Iterable[PriceInput],
    *,
    allow_zero: bool = False,
) -> list[float]:
    """Parse an iterable of raw sold prices, dropping invalid entries."""
    normalized: list[float] = []
    for item in raw_prices:
        parsed = parse_sold_price(item, allow_zero=allow_zero)
        if parsed is not None:
            normalized.append(parsed)
    return normalized


def _percentile(sorted_values: Sequence[float], q: float) -> float:
    """Compute linear-interpolated percentile ``q`` in ``[0, 1]`` for non-empty sorted data."""
    if not sorted_values:
        raise ValueError("sorted_values must not be empty")
    if len(sorted_values) == 1:
        return sorted_values[0]

    pos = q * (len(sorted_values) - 1)
    lower = math.floor(pos)
    upper = math.ceil(pos)
    if lower == upper:
        return sorted_values[lower]
    weight = pos - lower
    return sorted_values[lower] * (1.0 - weight) + sorted_values[upper] * weight


def confidence_label_for_sample_size(sample_size: int) -> str:
    """Return a sample-size confidence label: ``none``, ``low``, ``medium``, or ``high``."""
    if sample_size <= 0:
        return "none"
    if sample_size < 3:
        return "low"
    if sample_size < 8:
        return "medium"
    return "high"


def compute_price_bands(
    sold_prices: Iterable[PriceInput],
    *,
    allow_zero: bool = False,
) -> PriceBands:
    """Compute min, p25, median, p75, max, IQR, and confidence label from sold comps."""
    cleaned = sorted(normalize_sold_prices(sold_prices, allow_zero=allow_zero))
    n = len(cleaned)
    confidence = confidence_label_for_sample_size(n)

    if n == 0:
        return PriceBands(
            count=0,
            min_price=None,
            p25=None,
            median=None,
            p75=None,
            max_price=None,
            iqr=None,
            confidence=confidence,
        )

    p25 = _round_money(_percentile(cleaned, 0.25))
    median = _round_money(_percentile(cleaned, 0.50))
    p75 = _round_money(_percentile(cleaned, 0.75))
    return PriceBands(
        count=n,
        min_price=_round_money(cleaned[0]),
        p25=p25,
        median=median,
        p75=p75,
        max_price=_round_money(cleaned[-1]),
        iqr=_round_money(p75 - p25),
        confidence=confidence,
    )


def suggest_negotiation_target(
    asking_price: PriceInput,
    sold_prices: Union[PriceBands, Iterable[PriceInput]],
    *,
    default_discount_pct: float = 10.0,
    max_discount_pct: float = 40.0,
) -> NegotiationTarget:
    """Compute a suggested negotiation target and discount percentage against asking price.

    Strategy:
    - If ``asking_price`` cannot be parsed (or is non-positive), returns an ``unknown`` target.
    - If there are no valid comps, falls back to ``default_discount_pct`` (capped by ``max_discount_pct``).
    - If asking price is at or below ``p25``, suggests paying asking price (0% discount) as ``below_market``.
    - If asking price is between ``p25`` and ``median``, nudges toward ``p25`` (gentle discount).
    - If asking price is above ``median``, targets ``median`` (or ``p25`` if ``high`` confidence and
      asking price is above ``p75``), capped at ``max_discount_pct`` off asking price.
    """
    ask = parse_sold_price(asking_price, allow_zero=False)
    bands = sold_prices if isinstance(sold_prices, PriceBands) else compute_price_bands(sold_prices)

    if ask is None:
        return NegotiationTarget(
            asking_price=None,
            target_price=None,
            discount_amount=None,
            discount_pct=None,
            market_position="unknown",
            confidence=bands.confidence,
            rationale="Asking price is missing or invalid.",
        )

    safe_max_discount = max(0.0, min(100.0, float(max_discount_pct)))
    safe_default_discount = max(0.0, min(safe_max_discount, float(default_discount_pct)))

    if bands.count == 0 or bands.median is None or bands.p25 is None or bands.p75 is None:
        target = _round_money(ask * (1.0 - safe_default_discount / 100.0))
        discount_amt = _round_money(ask - target)
        discount_pct = _round_money((discount_amt / ask) * 100.0)
        return NegotiationTarget(
            asking_price=ask,
            target_price=target,
            discount_amount=discount_amt,
            discount_pct=discount_pct,
            market_position="unknown",
            confidence=bands.confidence,
            rationale="No comparable sold listings available; applying default opening discount.",
        )

    floor_target = _round_money(ask * (1.0 - safe_max_discount / 100.0))

    if ask <= bands.p25:
        market_position = "below_market"
        target = ask
        rationale = f"Asking price is at or below the p25 sold comp (${bands.p25:.2f}); strong deal as listed."
    elif ask <= bands.median:
        market_position = "at_market"
        # Aim halfway between asking price and p25 to keep the offer reasonable.
        raw_target = (ask + bands.p25) / 2.0
        target = _round_money(max(floor_target, min(ask, raw_target)))
        rationale = f"Asking price sits between p25 (${bands.p25:.2f}) and median (${bands.median:.2f}); light negotiation room."
    elif ask <= bands.p75:
        market_position = "above_market"
        target = _round_money(max(floor_target, min(ask, bands.median)))
        rationale = f"Asking price is above median (${bands.median:.2f}); anchor offer near median sold comp."
    else:
        market_position = "well_above_market"
        anchor = bands.p25 if bands.confidence == "high" else bands.median
        target = _round_money(max(floor_target, min(ask, anchor)))
        rationale = (
            f"Asking price is above p75 (${bands.p75:.2f}); "
            f"anchor offer near {'p25' if bands.confidence == 'high' else 'median'} (${anchor:.2f}), "
            f"capped at {safe_max_discount:.0f}% off asking."
        )

    discount_amt = _round_money(max(0.0, ask - target))
    discount_pct = _round_money((discount_amt / ask) * 100.0)

    return NegotiationTarget(
        asking_price=ask,
        target_price=target,
        discount_amount=discount_amt,
        discount_pct=discount_pct,
        market_position=market_position,
        confidence=bands.confidence,
        rationale=rationale,
    )
