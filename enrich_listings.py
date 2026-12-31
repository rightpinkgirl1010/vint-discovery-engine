"""Standalone, zero-dependency post-processor for resale listings.

Runs ``listing_signals.analyze_listing_signals`` on every listing in a
``data/listings.json`` payload while preserving original listing IDs, URLs, and
unrecognized fields verbatim. Optionally orders local events using
``route_planner.plan_weekend_route`` when ``route_planner.py`` is available.
"""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

try:
    from listing_signals import analyze_listing_signals as _analyze_listing_signals
except ImportError:  # pragma: no cover - exercised via unit tests
    _analyze_listing_signals = None

try:
    from route_planner import plan_weekend_route as _plan_weekend_route
except ImportError:  # pragma: no cover - exercised via unit tests
    _plan_weekend_route = None

DEFAULT_INPUT_PATH = Path("data/listings.json")
DEFAULT_ORIGIN: Tuple[float, float] = (39.4143, -77.4105)
DEFAULT_MAX_MILES = 25.0


def _empty_signals() -> Dict[str, Any]:
    """Return a safe empty signal structure when analysis is unavailable."""
    return {
        "is_bulk_lot": False,
        "estimated_item_count": 1,
        "price_per_item": None,
        "negotiation_signals": [],
        "shoe_sizes": [],
        "opportunity_score": 0,
        "deal_signal_score": 0,
        "deal_confidence": "insufficient_signal_data",
        "fit_score": 0,
        "score_breakdown": {
            "bulk_lot": 0,
            "price_per_item": 0,
            "negotiation_signals": 0,
        },
    }


def enrich_listing(
    listing: Any,
    analyzer: Optional[Callable[[dict], dict]] = _analyze_listing_signals,
) -> Any:
    """Return a new enriched listing dict without mutating the original.

    Original ``id`` and ``url`` values are preserved verbatim whenever present.
    Non-dict inputs are returned unchanged.
    """
    if not isinstance(listing, dict):
        return copy.deepcopy(listing)

    enriched = copy.deepcopy(listing)
    has_id = "id" in listing
    has_url = "url" in listing
    original_id = listing.get("id")
    original_url = listing.get("url")

    signals: Dict[str, Any]
    if callable(analyzer):
        try:
            # Pass a copy so analyzers can never mutate the source record.
            raw_signals = analyzer(copy.deepcopy(listing))
            signals = (
                copy.deepcopy(raw_signals)
                if isinstance(raw_signals, dict)
                else _empty_signals()
            )
        except Exception:
            signals = _empty_signals()
            signals["error"] = "signal_analysis_failed"
    else:
        signals = _empty_signals()
        signals["unavailable"] = True

    enriched["signals"] = signals

    # Guarantee original identifiers and URLs remain verbatim.
    if has_id:
        enriched["id"] = original_id
    if has_url:
        enriched["url"] = original_url

    return enriched


def order_local_events(
    events: Sequence[Any],
    origin: Tuple[float, float] = DEFAULT_ORIGIN,
    max_miles: float = DEFAULT_MAX_MILES,
    planner: Optional[Callable[..., List[dict]]] = _plan_weekend_route,
) -> Optional[List[dict]]:
    """Order local events via ``route_planner`` if available.

    Returns ``None`` when ``planner`` is unavailable so callers can skip routing
    gracefully while keeping ``enrich_listings.py`` standalone.
    """
    if not callable(planner):
        return None
    if not isinstance(events, list):
        return []
    safe_events = [copy.deepcopy(event) for event in events if isinstance(event, dict)]
    if not safe_events:
        return []
    return planner(safe_events, origin=origin, max_miles=max_miles)


def enrich_payload(
    payload: Any,
    origin: Tuple[float, float] = DEFAULT_ORIGIN,
    max_miles: float = DEFAULT_MAX_MILES,
    analyzer: Optional[Callable[[dict], dict]] = _analyze_listing_signals,
    planner: Optional[Callable[..., List[dict]]] = _plan_weekend_route,
    order_events: bool = True,
) -> Dict[str, Any]:
    """Enrich a full ``data/listings.json`` payload without mutating inputs.

    Accepts either the standard top-level dict (with a ``listings`` list and
    optional ``sales`` list) or a bare list of listing dicts.
    """
    if isinstance(payload, list):
        working: Dict[str, Any] = {"listings": copy.deepcopy(payload)}
    elif isinstance(payload, dict):
        working = copy.deepcopy(payload)
    else:
        working = {"listings": []}

    raw_listings = working.get("listings")
    if isinstance(raw_listings, list):
        working["listings"] = [
            enrich_listing(item, analyzer=analyzer) for item in raw_listings
        ]
    else:
        working["listings"] = []

    if order_events and isinstance(working.get("sales"), list) and working["sales"]:
        routed = order_local_events(
            working["sales"],
            origin=origin,
            max_miles=max_miles,
            planner=planner,
        )
        if routed is not None:
            working["routed_sales"] = routed

    return working


def enrich_listings_file(
    input_path: Path | str = DEFAULT_INPUT_PATH,
    output_path: Optional[Path | str] = None,
    origin: Tuple[float, float] = DEFAULT_ORIGIN,
    max_miles: float = DEFAULT_MAX_MILES,
    analyzer: Optional[Callable[[dict], dict]] = _analyze_listing_signals,
    planner: Optional[Callable[..., List[dict]]] = _plan_weekend_route,
    order_events: bool = True,
) -> Dict[str, Any]:
    """Read listings JSON from ``input_path``, enrich it, and optionally write out."""
    source = Path(input_path)
    payload = json.loads(source.read_text(encoding="utf-8"))
    enriched = enrich_payload(
        payload,
        origin=origin,
        max_miles=max_miles,
        analyzer=analyzer,
        planner=planner,
        order_events=order_events,
    )

    if output_path is not None:
        destination = Path(output_path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(
            json.dumps(enriched, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    return enriched


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Enrich resale listings with listing_signals and optional route ordering."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_INPUT_PATH,
        help="Path to input listings JSON file (default: data/listings.json).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Path to write enriched JSON. Omit to print summary only.",
    )
    parser.add_argument(
        "--in-place",
        action="store_true",
        help="Overwrite the input file with enriched output.",
    )
    parser.add_argument(
        "--origin-lat",
        type=float,
        default=DEFAULT_ORIGIN[0],
        help="Origin latitude for optional local event ordering.",
    )
    parser.add_argument(
        "--origin-lon",
        type=float,
        default=DEFAULT_ORIGIN[1],
        help="Origin longitude for optional local event ordering.",
    )
    parser.add_argument(
        "--max-miles",
        type=float,
        default=DEFAULT_MAX_MILES,
        help="Maximum distance in miles for optional local event ordering.",
    )
    parser.add_argument(
        "--skip-route",
        action="store_true",
        help="Disable optional local event ordering via route_planner.",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = _build_parser().parse_args(argv)
    output_path = args.input if args.in_place else args.output
    enriched = enrich_listings_file(
        input_path=args.input,
        output_path=output_path,
        origin=(args.origin_lat, args.origin_lon),
        max_miles=args.max_miles,
        order_events=not args.skip_route,
    )
    listing_count = len(enriched.get("listings", []))
    routed_count = len(enriched.get("routed_sales", []))
    print(f"Enriched {listing_count} listings (routed_sales={routed_count}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
