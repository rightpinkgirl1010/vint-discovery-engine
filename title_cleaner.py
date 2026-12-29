"""Standard-library title cleaner and match-badge reconciler for vint-discovery-engine.

Fixes two live-audit UI bugs on scraped Pinterest discovery cards:
1. Concatenated/CamelCase titles (e.g. ``"FurTrim Trench PrincessCut"``,
   ``"ChocolateBrown"``, ``"ShoulderBag"``, ``"Taylormasterpiece"``) are split
   cleanly while preserving real brand casing (e.g. ``AllSaints``, ``iPhone``,
   ``McQueen``, ``Levi's``).
2. Conflicting match badges (e.g. ``"Search match · below 50%"`` rendered
   alongside ``"Visual match score: 62%"``) are reconciled by cleanly separating
   keyword board relevance from image similarity.

Zero external dependencies; Python 3.9+ standard library only.
"""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

__all__ = [
    "PROTECTED_BRANDS",
    "MatchBadge",
    "MatchBadgeResult",
    "clean_title",
    "split_concatenated_token",
    "reconcile_match_badges",
    "reconcile_badge_strings",
]

# Canonical brand spellings mapped by stripped/lowercased alphanumeric key
# (preserving apostrophes in the canonical display form).
PROTECTED_BRANDS: Dict[str, str] = {
    "allsaints": "AllSaints",
    "all saints": "AllSaints",
    "iphone": "iPhone",
    "ipad": "iPad",
    "ipod": "iPod",
    "macbook": "MacBook",
    "imac": "iMac",
    "airpods": "AirPods",
    "mcqueen": "McQueen",
    "mccartney": "McCartney",
    "levis": "Levi's",
    "levi's": "Levi's",
    "arcteryx": "Arc'teryx",
    "arc'teryx": "Arc'teryx",
    "drmartens": "Dr. Martens",
    "dr.martens": "Dr. Martens",
    "laperla": "LaPerla",
    "lululemon": "lululemon",
    "ebay": "eBay",
    "paypal": "PayPal",
    "youtube": "YouTube",
    "playstation": "PlayStation",
    "fitbit": "FitBit",
    "asos": "ASOS",
    "dkny": "DKNY",
    "ysl": "YSL",
    "ugg": "UGG",
    "lkbennett": "L.K.Bennett",
    "offwhite": "Off-White",
    "off-white": "Off-White",
    "miumiu": "Miu Miu",
    "maxmara": "Max Mara",
    "sportmax": "Sportmax",
    "jcrew": "J.Crew",
    "j.crew": "J.Crew",
}

# Lowercase words that should stay intact (never split into smaller pieces).
_KEEP_INTACT_WORDS = frozenset(
    {
        "masterpiece",
        "chocolate",
        "princess",
        "shoulder",
        "crossbody",
        "oversized",
        "cashmere",
        "burgundy",
        "champagne",
        "espresso",
        "charcoal",
        "vintage",
        "aesthetic",
        "collection",
        "cardigan",
        "pullover",
        "jumpsuit",
        "romper",
        "sundress",
        "overcoat",
        "raincoat",
        "windbreaker",
        "turtleneck",
        "sweatshirt",
        "hoodie",
        "leather",
        "suede",
        "velvet",
        "satin",
        "cotton",
        "linen",
        "denim",
        "pleated",
        "ruffled",
        "fitted",
        "cropped",
        "tailored",
        "classic",
        "modern",
        "designer",
        "luxury",
        "taylor",
        "edition",
        "couture",
        "silhouette",
        "statement",
        "essentials",
        "handbag",
        "backpack",
        "satchel",
        "trenchcoat",
        "waistcoat",
        "peacoat",
        "camel",
        "ivory",
        "cream",
        "beige",
        "olive",
        "blush",
        "brown",
        "black",
        "white",
        "green",
        "silver",
        "gold",
        "rose",
        "pearl",
        "collar",
        "sleeve",
        "pocket",
        "button",
        "buckle",
        "zipper",
        "skirt",
        "dress",
        "jacket",
        "blazer",
        "blouse",
        "shirt",
        "pants",
        "jeans",
        "shorts",
        "boots",
        "heels",
        "shoes",
        "sneaker",
        "sandal",
        "scarf",
        "belt",
        "purse",
        "clutch",
        "wallet",
        "tote",
        "trim",
        "fur",
        "faux",
        "silk",
        "lace",
        "wool",
        "knit",
        "midi",
        "mini",
        "maxi",
        "trench",
        "coat",
        "top",
        "bag",
        "bags",
        "hat",
        "cut",
        "fit",
        "set",
        "look",
        "core",
        "red",
        "blue",
        "pink",
        "navy",
        "sage",
        "tan",
        "gray",
        "grey",
    }
)

# Vocabulary used strictly for segmenting lowercase-concatenated compounds
# such as "Taylormasterpiece" -> ["Taylor", "masterpiece"].
_SEGMENT_VOCAB = _KEEP_INTACT_WORDS | frozenset(
    {
        "girl",
        "boy",
        "woman",
        "women",
        "mens",
        "lady",
        "queen",
        "king",
        "star",
        "moon",
        "summer",
        "winter",
        "spring",
        "autumn",
        "fall",
        "night",
        "day",
        "party",
        "formal",
        "casual",
        "street",
        "chic",
        "soft",
        "dark",
        "light",
        "warm",
        "cool",
        "deep",
        "pale",
        "rich",
        "high",
        "low",
        "long",
        "short",
        "wide",
        "slim",
        "tight",
        "loose",
        "open",
        "back",
        "front",
        "neck",
        "waist",
        "strap",
        "chain",
        "patch",
        "print",
        "plaid",
        "check",
        "stripe",
        "floral",
        "pearl",
        "gem",
        "stud",
        "bow",
        "tie",
        "wrap",
        "knot",
        "fringe",
        "sheer",
        "mesh",
        "tulle",
        "tweed",
        "cord",
        "jean",
        "vest",
        "cape",
        "gown",
        "robe",
        "slip",
        "tank",
        "tee",
        "polo",
        "suit",
        "boot",
        "heel",
        "flat",
        "mule",
        "pump",
        "loafer",
        "shoe",
        "sock",
        "ring",
        "cuff",
        "drop",
        "hoop",
        "watch",
        "frame",
        "lens",
        "style",
        "piece",
        "wear",
        "shop",
        "find",
        "rare",
        "true",
        "orig",
        "new",
        "old",
        "pro",
    }
)

# Regex patterns for CamelCase and alphanumeric transitions.
_CAMEL_BOUNDARY_RE = re.compile(
    r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])"
)
_WHITESPACE_RE = re.compile(r"\s+")
_PERCENT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*%")
_BELOW_PERCENT_RE = re.compile(r"\b(?:below|under|<)\s*(\d+(?:\.\d+)?)\s*%", re.I)


def _brand_lookup(
    token: str,
    extra_brands: Optional[Dict[str, str]] = None,
) -> Optional[str]:
    """Return canonical brand casing if *token* matches a protected brand."""
    key = token.lower()
    if extra_brands:
        extra_map = {k.lower(): v for k, v in extra_brands.items()}
        if key in extra_map:
            return extra_map[key]
        stripped_key = key.replace("'", "")
        if stripped_key in extra_map:
            return extra_map[stripped_key]

    if key in PROTECTED_BRANDS:
        return PROTECTED_BRANDS[key]

    # Match exact alphanumeric form (e.g. "Levis" -> "Levi's").
    alpha_key = re.sub(r"[^a-z0-9]", "", key)
    if alpha_key in PROTECTED_BRANDS:
        # Avoid turning ordinary uppercase words into brand if punctuation differs
        # unless the token itself matches closely (letters/apostrophes/dots/hyphens).
        if re.fullmatch(r"[A-Za-z0-9'.-]+", token):
            return PROTECTED_BRANDS[alpha_key]
    return None


def _segment_lowercase_compound(token: str) -> List[str]:
    """Split a concatenated word like ``'Taylormasterpiece'`` using DP.

    Returns ``[token]`` unchanged if the token is already a known single word
    or cannot be cleanly covered by 2+ known vocabulary words (minimum 3 chars
    per piece to avoid noisy splits).
    """
    lower = token.lower()
    if len(lower) < 6 or lower in _KEEP_INTACT_WORDS:
        return [token]
    if not lower.isalpha():
        return [token]

    n = len(lower)
    # dp[i] = (score, parts_list) for prefix lower[:i]; lower score is better
    # (fewer pieces, preferring longer words).
    dp: List[Optional[Tuple[int, List[str]]]] = [None] * (n + 1)
    dp[0] = (0, [])

    for i in range(n):
        if dp[i] is None:
            continue
        cur_score, cur_parts = dp[i]  # type: ignore[misc]
        for j in range(i + 3, n + 1):
            piece = lower[i:j]
            if piece in _SEGMENT_VOCAB:
                # Penalize each piece so fewer/longer words win.
                candidate_score = cur_score + 100 - len(piece)
                prev = dp[j]
                if prev is None or candidate_score < prev[0]:
                    dp[j] = (candidate_score, cur_parts + [piece])

    result = dp[n]
    if result is None or len(result[1]) < 2:
        return [token]

    raw_parts = result[1]
    # Apply clean casing: preserve leading capitalization style, and
    # title-case parts when the original token started with an uppercase letter
    # or contained mixed case.
    if token[0].isupper():
        return [p.capitalize() for p in raw_parts]
    return raw_parts


def split_concatenated_token(
    token: str,
    extra_brands: Optional[Dict[str, str]] = None,
) -> List[str]:
    """Split a single scraped token into clean display words.

    Preserves trailing/leading punctuation (quotes, commas, parentheses) and
    real brand names from :data:`PROTECTED_BRANDS` or *extra_brands*.
    """
    if not token:
        return []

    # Separate leading/trailing punctuation while keeping internal apostrophes,
    # dots, and hyphens (needed for Levi's, Dr. Martens, L.K.Bennett, Off-White).
    match = re.match(r"^([^A-Za-z0-9]*)([A-Za-z0-9](?:[A-Za-z0-9'.-]*[A-Za-z0-9])?)([^A-Za-z0-9]*)$", token)
    if not match:
        return [token]

    prefix, core, suffix = match.groups()

    canonical_brand = _brand_lookup(core, extra_brands=extra_brands)
    if canonical_brand is not None:
        return [f"{prefix}{canonical_brand}{suffix}"]

    # Step 1: CamelCase split (e.g. "FurTrim" -> ["Fur", "Trim"],
    # "ChocolateBrown" -> ["Chocolate", "Brown"], "ShoulderBag" -> ["Shoulder", "Bag"]).
    camel_parts = [p for p in _CAMEL_BOUNDARY_RE.split(core) if p]

    # Step 2: Check each part for lowercase concatenation (e.g. "Taylormasterpiece").
    final_parts: List[str] = []
    for part in camel_parts:
        part_brand = _brand_lookup(part, extra_brands=extra_brands)
        if part_brand is not None:
            final_parts.append(part_brand)
        else:
            final_parts.extend(_segment_lowercase_compound(part))

    if not final_parts:
        return [token]

    final_parts[0] = f"{prefix}{final_parts[0]}"
    final_parts[-1] = f"{final_parts[-1]}{suffix}"
    return final_parts


def clean_title(
    raw_title: str,
    extra_brands: Optional[Iterable[str]] = None,
) -> str:
    """Clean a scraped Pinterest title by splitting concatenated/CamelCase words.

    Examples
    --------
    >>> clean_title("FurTrim Trench PrincessCut")
    'Fur Trim Trench Princess Cut'
    >>> clean_title("ChocolateBrown")
    'Chocolate Brown'
    >>> clean_title("ShoulderBag")
    'Shoulder Bag'
    >>> clean_title("Taylormasterpiece")
    'Taylor Masterpiece'
    >>> clean_title("AllSaints LeatherJacket iPhone Case McQueen Levi's")
    "AllSaints Leather Jacket iPhone Case McQueen Levi's"
    """
    if not raw_title or not raw_title.strip():
        return ""

    brand_map: Optional[Dict[str, str]] = None
    if extra_brands:
        brand_map = {b.lower(): b for b in extra_brands if b}

    normalized = _WHITESPACE_RE.sub(" ", raw_title.strip())
    output_tokens: List[str] = []

    for token in normalized.split(" "):
        output_tokens.extend(split_concatenated_token(token, extra_brands=brand_map))

    return " ".join(output_tokens)


def _normalize_score(score: Optional[float]) -> Optional[float]:
    """Normalize a score given as 0.0–1.0 or 0–100 into 0.0–1.0."""
    if score is None:
        return None
    if score < 0:
        raise ValueError(f"Match score cannot be negative: {score}")
    normalized = score / 100.0 if score > 1.0 else float(score)
    if normalized > 1.0:
        raise ValueError(f"Match score exceeds 100%: {score}")
    return normalized


def _format_percent(score: float) -> str:
    return f"{round(score * 100)}%"


def _tier_for_score(score: float, low_threshold: float, high_threshold: float) -> str:
    if score >= high_threshold:
        return "high"
    if score >= low_threshold:
        return "medium"
    return "low"


@dataclass(frozen=True)
class MatchBadge:
    """Single reconciled UI badge with explicit channel separation."""

    channel: str  # "visual" | "keyword"
    label: str
    score: Optional[float]
    tier: str  # "high" | "medium" | "low"


@dataclass(frozen=True)
class MatchBadgeResult:
    """Reconciled match-badge output for a discovery card."""

    primary_badge: Optional[MatchBadge]
    secondary_badge: Optional[MatchBadge]
    badges: Tuple[MatchBadge, ...]
    conflict_resolved: bool
    reason: str

    @property
    def display_labels(self) -> Tuple[str, ...]:
        return tuple(badge.label for badge in self.badges)


def reconcile_match_badges(
    *,
    keyword_score: Optional[float] = None,
    visual_score: Optional[float] = None,
    keyword_below_threshold: bool = False,
    low_threshold: float = 0.50,
    high_threshold: float = 0.75,
    include_secondary_keyword: bool = False,
) -> MatchBadgeResult:
    """Reconcile keyword board relevance and image similarity badges.

    Guarantees that no card ever renders a contradictory pair like
    ``"Search match · below 50%"`` together with ``"Visual match score: 62%"``.

    Parameters
    ----------
    keyword_score:
        Board/text search relevance in ``[0.0, 1.0]`` or ``[0, 100]``.
    visual_score:
        Image similarity score in ``[0.0, 1.0]`` or ``[0, 100]``.
    keyword_below_threshold:
        True when the upstream payload only provides a qualitative flag
        (e.g. ``"Search match · below 50%"``) without a numeric keyword score.
    low_threshold:
        Cutoff separating low vs. medium confidence (default ``0.50``).
    high_threshold:
        Cutoff separating medium vs. high confidence (default ``0.75``).
    include_secondary_keyword:
        When True and a conflict occurs (low keyword relevance + >=50% visual
        match), emit a non-contradictory secondary context badge labeled
        ``"Board relevance: low keyword overlap"`` instead of suppressing it.
    """
    kw = _normalize_score(keyword_score)
    vis = _normalize_score(visual_score)

    has_low_kw = keyword_below_threshold or (kw is not None and kw < low_threshold)
    has_kw = kw is not None or keyword_below_threshold

    visual_badge: Optional[MatchBadge] = None
    if vis is not None:
        visual_badge = MatchBadge(
            channel="visual",
            label=f"Visual match: {_format_percent(vis)}",
            score=vis,
            tier=_tier_for_score(vis, low_threshold, high_threshold),
        )

    keyword_badge: Optional[MatchBadge] = None
    if kw is not None:
        keyword_badge = MatchBadge(
            channel="keyword",
            label=f"Board relevance: {_format_percent(kw)}",
            score=kw,
            tier=_tier_for_score(kw, low_threshold, high_threshold),
        )
    elif keyword_below_threshold:
        keyword_badge = MatchBadge(
            channel="keyword",
            label=f"Board relevance: below {_format_percent(low_threshold)}",
            score=None,
            tier="low",
        )

    # Case 1: Nothing available.
    if visual_badge is None and keyword_badge is None:
        return MatchBadgeResult(
            primary_badge=None,
            secondary_badge=None,
            badges=(),
            conflict_resolved=False,
            reason="no_scores_provided",
        )

    # Case 2: Single channel available.
    if visual_badge is not None and keyword_badge is None:
        return MatchBadgeResult(
            primary_badge=visual_badge,
            secondary_badge=None,
            badges=(visual_badge,),
            conflict_resolved=False,
            reason="visual_only",
        )
    if keyword_badge is not None and visual_badge is None:
        return MatchBadgeResult(
            primary_badge=keyword_badge,
            secondary_badge=None,
            badges=(keyword_badge,),
            conflict_resolved=False,
            reason="keyword_only",
        )

    assert visual_badge is not None and keyword_badge is not None

    # Case 3: Exact live-audit conflict:
    # Low/below-threshold keyword relevance alongside >=50% visual similarity.
    if has_low_kw and vis is not None and vis >= low_threshold:
        if include_secondary_keyword:
            secondary = MatchBadge(
                channel="keyword",
                label="Board relevance: low keyword overlap",
                score=kw,
                tier="low",
            )
            return MatchBadgeResult(
                primary_badge=visual_badge,
                secondary_badge=secondary,
                badges=(visual_badge, secondary),
                conflict_resolved=True,
                reason="visual_promoted_keyword_relabeled",
            )
        return MatchBadgeResult(
            primary_badge=visual_badge,
            secondary_badge=None,
            badges=(visual_badge,),
            conflict_resolved=True,
            reason="visual_promoted_low_keyword_suppressed",
        )

    # Case 4: Both channels aligned — show strongest signal first with distinct labels.
    if has_kw and kw is not None and vis is not None and kw > vis:
        return MatchBadgeResult(
            primary_badge=keyword_badge,
            secondary_badge=visual_badge,
            badges=(keyword_badge, visual_badge),
            conflict_resolved=False,
            reason="both_channels_keyword_higher",
        )

    return MatchBadgeResult(
        primary_badge=visual_badge,
        secondary_badge=keyword_badge,
        badges=(visual_badge, keyword_badge),
        conflict_resolved=False,
        reason="both_channels_visual_higher",
    )


def reconcile_badge_strings(
    raw_badges: Sequence[str],
    *,
    low_threshold: float = 0.50,
    high_threshold: float = 0.75,
    include_secondary_keyword: bool = False,
) -> MatchBadgeResult:
    """Parse legacy UI badge strings and return reconciled badges.

    Handles the exact live-audit format:
    ``["Search match · below 50%", "Visual match score: 62%"]``.
    """
    keyword_score: Optional[float] = None
    visual_score: Optional[float] = None
    keyword_below_threshold = False

    for raw in raw_badges:
        text = raw.strip()
        lower = text.lower()

        if "visual" in lower or "image" in lower:
            pct = _PERCENT_RE.search(text)
            if pct:
                visual_score = float(pct.group(1))
        elif "search" in lower or "keyword" in lower or "board" in lower:
            below = _BELOW_PERCENT_RE.search(text)
            if below:
                keyword_below_threshold = True
                # Only overwrite threshold hint if caller passed default;
                # keep comparison grounded in the parsed flag.
                continue
            pct = _PERCENT_RE.search(text)
            if pct:
                keyword_score = float(pct.group(1))

    return reconcile_match_badges(
        keyword_score=keyword_score,
        visual_score=visual_score,
        keyword_below_threshold=keyword_below_threshold,
        low_threshold=low_threshold,
        high_threshold=high_threshold,
        include_secondary_keyword=include_secondary_keyword,
    )
