"""Standalone, zero-dependency listing signal analyzer.

Analyzes resale listing dictionaries for bulk lot cues, per-item pricing,
seller negotiation signals, explicitly labeled target shoe sizes, and an
additive 0-100 opportunity score with a transparent breakdown.
"""

from __future__ import annotations

import datetime
import math
import re
from email.utils import parsedate_to_datetime
from typing import Any, Dict, List, Optional

# Ordered patterns for negotiation signals (excluding age-based long_listed).
_NEGOTIATION_PATTERNS: List[tuple[str, tuple[re.Pattern[str], ...]]] = [
    (
        "moving_sale",
        (
            re.compile(r"\bmoving\s+sale\b", re.IGNORECASE),
            re.compile(r"\bmoving\s+out\b", re.IGNORECASE),
            re.compile(r"\brelocat(?:ing|ion)\b", re.IGNORECASE),
            re.compile(r"\bdownsizing\b", re.IGNORECASE),
            re.compile(r"\bleaving\s+town\b", re.IGNORECASE),
            re.compile(r"\bmust\s+go\b", re.IGNORECASE),
            re.compile(r"\bneed\s+gone\b", re.IGNORECASE),
        ),
    ),
    (
        "estate_inherited",
        (
            re.compile(r"\bestate\s+clean[\s-]?out\b", re.IGNORECASE),
            re.compile(r"\bestate\s+sale\b", re.IGNORECASE),
            re.compile(r"\bestate\b", re.IGNORECASE),
            re.compile(r"\binherited\b", re.IGNORECASE),
            re.compile(r"\bprobate\b", re.IGNORECASE),
            re.compile(r"\bpassed\s+away\b", re.IGNORECASE),
            re.compile(r"\bdeceased\b", re.IGNORECASE),
            re.compile(r"\bheirloom\b", re.IGNORECASE),
        ),
    ),
    (
        "storage_cleanout",
        (
            re.compile(r"\bstorage\s+unit\b", re.IGNORECASE),
            re.compile(r"\bstorage\s+locker\b", re.IGNORECASE),
            re.compile(r"\bstorage\s+clean[\s-]?out\b", re.IGNORECASE),
            re.compile(r"\bgarage\s+clean[\s-]?out\b", re.IGNORECASE),
            re.compile(r"\battic\s+clean[\s-]?out\b", re.IGNORECASE),
            re.compile(r"\bbasement\s+clean[\s-]?out\b", re.IGNORECASE),
            re.compile(r"\bcloset\s+clean[\s-]?out\b", re.IGNORECASE),
            re.compile(r"\bclean[\s-]?out\b", re.IGNORECASE),
        ),
    ),
    (
        "make_offer",
        (
            re.compile(r"\bmake\s+(?:an\s+)?offer\b", re.IGNORECASE),
            re.compile(r"\bopen\s+to\s+offers\b", re.IGNORECASE),
            re.compile(r"\baccepting\s+offers\b", re.IGNORECASE),
            re.compile(r"\bbest\s+offer\b", re.IGNORECASE),
            re.compile(r"\bo\.?b\.?o\.?\b", re.IGNORECASE),
            re.compile(r"\bnegotiable\b", re.IGNORECASE),
            re.compile(r"\bor\s+offer\b", re.IGNORECASE),
        ),
    ),
    (
        "bundle",
        (
            re.compile(r"\bbundle(?:\s+(?:deal|discount|of|lot))?\b", re.IGNORECASE),
            re.compile(r"\bcombine(?:d)?\s+shipping\b", re.IGNORECASE),
            re.compile(r"\btake\s+(?:it\s+)?all\b", re.IGNORECASE),
            re.compile(r"\bdiscount\s+for\s+multiple\b", re.IGNORECASE),
        ),
    ),
]

# Explicit count patterns for bulk lots.
_EXPLICIT_COUNT_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b(?:lot|bundle|set|pack|box|bag|collection|group|stash|haul)\s+of\s+(\d{1,4})\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(\d{1,4})[\s-]?(?:piece|pieces|pc|pcs|item|items|pair|pairs|garment|garments|shirt|shirts|jacket|jackets|shoe|shoes|sneaker|sneakers)\b",
        re.IGNORECASE,
    ),
    re.compile(r"\bx\s*(\d{1,4})\b", re.IGNORECASE),
    re.compile(r"\b(\d{1,4})\s*x\b", re.IGNORECASE),
)

# Bulk keywords that indicate a lot even without an explicit item count.
_BULK_KEYWORD_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bbulk\s+lot\b", re.IGNORECASE),
    re.compile(r"\bwholesale\b", re.IGNORECASE),
    re.compile(r"\breseller\s+lot\b", re.IGNORECASE),
    re.compile(r"\bjob\s+lot\b", re.IGNORECASE),
    re.compile(r"\bmystery\s+box\b", re.IGNORECASE),
    re.compile(r"\bgarage\s+sale\s+lot\b", re.IGNORECASE),
    re.compile(r"\bassorted\s+lot\b", re.IGNORECASE),
    re.compile(r"\bmultiple\s+items\b", re.IGNORECASE),
    re.compile(r"\bclothing\s+lot\b", re.IGNORECASE),
    re.compile(r"\bshoe\s+lot\b", re.IGNORECASE),
    re.compile(r"\bbundle\s+lot\b", re.IGNORECASE),
    re.compile(r"\blot\b", re.IGNORECASE),
)

# Explicitly labeled target shoe sizes: US 10-12 (incl. 10.5, 11.5) and EU 41-46.
_US_SHOE_SIZE_RE = re.compile(
    r"(?:\bU\.?S\.?\s*(?:size\s*)?(10(?:\.5)?|11(?:\.5)?|12)\b"
    r"|\b(?:size\s*)?(10(?:\.5)?|11(?:\.5)?|12)\s*U\.?S\.?\b)",
    re.IGNORECASE,
)

_EU_SHOE_SIZE_RE = re.compile(
    r"(?:\b(?:EU|EUR|European)\s*(?:size\s*)?(4[1-6])\b"
    r"|\b(?:size\s*)?(4[1-6])\s*(?:EU|EUR)\b)",
    re.IGNORECASE,
)

_PRICE_NUMBER_RE = re.compile(r"-?\d+(?:,\d{3})*(?:\.\d+)?")


def _safe_text(value: Any) -> str:
    """Return a stripped string for string values, or empty string otherwise."""
    if isinstance(value, str):
        return value.strip()
    return ""


def _parse_price(value: Any) -> Optional[float]:
    """Parse a listing price into a non-negative float, or None if invalid."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        num = float(value)
        if not math.isfinite(num) or num < 0:
            return None
        return num
    if isinstance(value, str):
        cleaned = value.strip()
        if not cleaned:
            return None
        match = _PRICE_NUMBER_RE.search(cleaned)
        if not match:
            return None
        try:
            num = float(match.group(0).replace(",", ""))
        except ValueError:
            return None
        if not math.isfinite(num) or num < 0:
            return None
        return num
    return None


def _parse_age_days(value: Any) -> Optional[float]:
    """Parse age_days into a non-negative float, or None if invalid."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        num = float(value)
        if not math.isfinite(num) or num < 0:
            return None
        return num
    if isinstance(value, str):
        cleaned = value.strip()
        if not cleaned:
            return None
        try:
            num = float(cleaned)
        except ValueError:
            return None
        if not math.isfinite(num) or num < 0:
            return None
        return num
    return None


def _parse_listing_age_days(listing: dict) -> Optional[float]:
    """Derive listing age from source timestamps when age_days is absent.

    Prefer the collector's checked timestamp as the reference so enrichment is
    deterministic for a saved snapshot and does not depend on the machine clock.
    """
    explicit = _parse_age_days(listing.get("age_days"))
    if explicit is not None:
        return explicit

    def parse_stamp(value: Any) -> Optional[datetime.datetime]:
        if isinstance(value, datetime.datetime):
            stamp = value
        elif isinstance(value, str) and value.strip():
            cleaned = value.strip()
            try:
                stamp = datetime.datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
            except ValueError:
                try:
                    stamp = parsedate_to_datetime(cleaned)
                except (TypeError, ValueError, OverflowError):
                    return None
        else:
            return None
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=datetime.timezone.utc)
        return stamp.astimezone(datetime.timezone.utc)

    listed = next(
        (listing.get(key) for key in ("listed", "created_at", "published_at", "date_posted")
         if listing.get(key)),
        None,
    )
    checked = next(
        (listing.get(key) for key in ("checked", "collected_at", "updated")
         if listing.get(key)),
        None,
    )
    listed_at = parse_stamp(listed)
    if listed_at is None:
        return None
    reference_at = parse_stamp(checked) or datetime.datetime.now(datetime.timezone.utc)
    age = (reference_at - listed_at).total_seconds() / 86400.0
    return age if math.isfinite(age) and age >= 0 else None


def _detect_bulk_lot(text: str) -> tuple[bool, int]:
    """Detect whether the listing describes a bulk lot and estimate item count."""
    best_count = 0
    for pattern in _EXPLICIT_COUNT_PATTERNS:
        for match in pattern.finditer(text):
            try:
                count = int(match.group(1))
            except (TypeError, ValueError):
                continue
            if 2 <= count <= 1000 and count > best_count:
                best_count = count

    if best_count >= 2:
        return True, best_count

    for pattern in _BULK_KEYWORD_PATTERNS:
        if pattern.search(text):
            # A lot is mentioned, but its item count is not documented.
            # Never invent three items or divide the asking price by a guess.
            return True, 0

    return False, 1


def _extract_negotiation_signals(text: str, age_days: Optional[float]) -> List[str]:
    """Extract ordered, deduplicated negotiation signals from listing text and age."""
    signals: List[str] = []
    for signal_name, patterns in _NEGOTIATION_PATTERNS:
        if any(pattern.search(text) for pattern in patterns):
            signals.append(signal_name)

    if age_days is not None and age_days >= 30 and "long_listed" not in signals:
        signals.append("long_listed")

    return signals


def _extract_shoe_sizes(text: str) -> List[str]:
    """Extract explicitly labeled target US (10-12, 10.5, 11.5) and EU (41-46) sizes."""
    found: List[tuple[int, str]] = []
    seen: set[str] = set()

    for match in _US_SHOE_SIZE_RE.finditer(text):
        size_val = match.group(1) or match.group(2)
        if not size_val:
            continue
        label = f"US {size_val}"
        if label not in seen:
            seen.add(label)
            found.append((match.start(), label))

    for match in _EU_SHOE_SIZE_RE.finditer(text):
        size_val = match.group(1) or match.group(2)
        if not size_val:
            continue
        label = f"EU {size_val}"
        if label not in seen:
            seen.add(label)
            found.append((match.start(), label))

    found.sort(key=lambda item: item[0])
    return [label for _, label in found]


def _score_listing(
    is_bulk_lot: bool,
    estimated_item_count: int,
    price_per_item: Optional[float],
    negotiation_signals: List[str],
    shoe_sizes: List[str],
) -> tuple[int, Dict[str, int]]:
    """Compute a transparent 0-100 additive opportunity score and breakdown."""
    bulk_score = 0
    if is_bulk_lot:
        bulk_score = 5 if estimated_item_count < 2 else 20
        if estimated_item_count >= 5:
            bulk_score += 5

    # A low sticker price is not proof of a bargain. Only score per-item price
    # when the seller states a concrete quantity and the division is factual.
    price_score = 0
    if is_bulk_lot and estimated_item_count >= 2 and price_per_item is not None:
        if price_per_item <= 10.0:
            price_score = 20
        elif price_per_item <= 20.0:
            price_score = 15
        elif price_per_item <= 35.0:
            price_score = 10
        elif price_per_item <= 60.0:
            price_score = 5

    negotiation_score = min(len(negotiation_signals) * 10, 40)

    breakdown: Dict[str, int] = {
        "bulk_lot": bulk_score,
        "price_per_item": price_score,
        "negotiation_signals": negotiation_score,
    }
    total = max(0, min(100, sum(breakdown.values())))
    return int(total), breakdown


def analyze_listing_signals(listing: dict) -> dict:
    """Analyze a resale listing dictionary and return structured opportunity signals.

    Args:
        listing: Dictionary with optional keys such as ``title``, ``description``,
            ``price``, ``age_days``, and ``size``. Non-dict inputs are handled safely.

    Returns:
        Dictionary containing:
            - ``is_bulk_lot`` (bool)
            - ``estimated_item_count`` (int)
            - ``price_per_item`` (float | None)
            - ``negotiation_signals`` (list[str])
            - ``shoe_sizes`` (list[str])
            - ``opportunity_score`` (int, 0-100)
            - ``score_breakdown`` (dict[str, int])
    """
    if not isinstance(listing, dict):
        listing = {}

    parts = [
        _safe_text(listing.get("title")),
        _safe_text(listing.get("description")),
        _safe_text(listing.get("size")),
    ]
    combined_text = " ".join(part for part in parts if part)

    price = _parse_price(listing.get("price"))
    age_days = _parse_listing_age_days(listing)

    is_bulk_lot, estimated_item_count = _detect_bulk_lot(combined_text)
    price_per_item: Optional[float] = (
        round(price / estimated_item_count, 2)
        if price is not None and estimated_item_count > 0
        else None
    )
    negotiation_signals = _extract_negotiation_signals(combined_text, age_days)
    shoe_sizes = _extract_shoe_sizes(combined_text)
    opportunity_score, score_breakdown = _score_listing(
        is_bulk_lot=is_bulk_lot,
        estimated_item_count=estimated_item_count,
        price_per_item=price_per_item,
        negotiation_signals=negotiation_signals,
        shoe_sizes=shoe_sizes,
    )

    return {
        "is_bulk_lot": is_bulk_lot,
        "estimated_item_count": estimated_item_count,
        "price_per_item": price_per_item,
        "negotiation_signals": negotiation_signals,
        "shoe_sizes": shoe_sizes,
        # Backward-compatible name; this is a listing-signal score, not a
        # market-value estimate or proof that an item is underpriced.
        "opportunity_score": opportunity_score,
        "deal_signal_score": opportunity_score,
        "deal_confidence": "signals_only_not_market_value",
        "fit_score": 15 if shoe_sizes else 0,
        "score_breakdown": score_breakdown,
    }
