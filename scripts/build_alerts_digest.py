#!/usr/bin/env python3
"""Build a unified static data/alerts_digest.json snapshot using Python stdlib only."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA_DIR = REPO_ROOT / "data"
DEFAULT_OUTPUT_PATH = DEFAULT_DATA_DIR / "alerts_digest.json"

EXCLUDED_TERMS: tuple[str, ...] = ("baby me", "feed.rss", "rightpinkgirl1010")
MIN_VISUAL_SIMILARITY = 0.80


def is_excluded_text(value: Any) -> bool:
    """Return True if value contains any excluded term (case-insensitive)."""
    if value is None:
        return False
    text = str(value).lower()
    return any(term in text for term in EXCLUDED_TERMS)


def record_is_excluded(record: dict[str, Any], fields: tuple[str, ...] | None = None) -> bool:
    """Return True if any checked field in record contains an excluded term."""
    if fields is None:
        keys = record.keys()
    else:
        keys = (key for key in fields if key in record)
    for key in keys:
        val = record.get(key)
        if isinstance(val, (str, int, float)):
            if is_excluded_text(val):
                return True
        elif isinstance(val, list):
            if any(is_excluded_text(item) for item in val):
                return True
    return False


def parse_iso_datetime(value: Any) -> datetime | None:
    """Parse an ISO-8601 timestamp string into a timezone-aware datetime."""
    if not isinstance(value, str) or not value.strip():
        return None
    raw = value.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def load_json_file(path: Path) -> tuple[Any | None, bool, str | None]:
    """Load JSON safely, returning (data, loaded_cleanly, error_message)."""
    if not path.is_file():
        return None, False, "file_not_found"
    try:
        with path.open("r", encoding="utf-8") as fh:
            return json.load(fh), True, None
    except (OSError, json.JSONDecodeError) as exc:
        return None, False, type(exc).__name__


def parse_similarity(value: Any) -> float | None:
    """Parse numeric visual similarity, rejecting booleans and invalid values."""
    if isinstance(value, bool) or value is None:
        return None
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    if num != num:
        return None
    return num


def _sanitize_value(value: Any) -> Any:
    """Strip values containing excluded terms."""
    if isinstance(value, str) and is_excluded_text(value):
        return None
    return value


def extract_high_confidence_matches(
    listings_data: dict[str, Any] | None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Return ONLY real qualified visual matches matching strict criteria."""
    listings = []
    if isinstance(listings_data, dict) and isinstance(listings_data.get("listings"), list):
        listings = listings_data["listings"]

    matches: list[dict[str, Any]] = []
    scanned = 0
    excluded_count = 0

    for item in listings:
        if not isinstance(item, dict):
            continue
        scanned += 1

        if record_is_excluded(
            item,
            ("title", "brand", "source", "platform", "url", "description", "pin", "image"),
        ):
            excluded_count += 1
            continue

        if item.get("qualified_visual_match") is not True:
            continue
        if bool(item.get("image_reuse_warning")):
            continue

        sim = parse_similarity(item.get("visual_similarity"))
        if sim is None or sim < MIN_VISUAL_SIMILARITY:
            continue

        matches.append(
            {
                "id": _sanitize_value(item.get("id")),
                "title": _sanitize_value(item.get("title")),
                "platform": _sanitize_value(item.get("platform")),
                "source": _sanitize_value(item.get("source")),
                "price": item.get("price"),
                "currency": item.get("price_currency") or item.get("currency"),
                "url": _sanitize_value(item.get("url")),
                "image": _sanitize_value(item.get("image")),
                "visual_similarity": sim,
                "qualified_visual_match": True,
                "image_reuse_warning": False,
                "checked": _sanitize_value(item.get("checked")),
            }
        )

    matches.sort(key=lambda entry: entry.get("visual_similarity", 0.0), reverse=True)

    if matches:
        status = "ok"
        note = f"{len(matches)} qualified visual match(es) met all strict criteria."
    else:
        status = "no_qualified_matches"
        note = (
            "No qualified visual matches yet (requires qualified_visual_match=true, "
            "image_reuse_warning=false, and visual_similarity>=0.80)."
        )

    summary = {
        "status": status,
        "count": len(matches),
        "scanned_listings": scanned,
        "excluded_listings": excluded_count,
        "criteria": {
            "qualified_visual_match": True,
            "image_reuse_warning": False,
            "min_visual_similarity": MIN_VISUAL_SIMILARITY,
        },
        "note": note,
    }
    return matches, summary


def _extract_hours(event: dict[str, Any]) -> Any:
    if "hours" in event and event.get("hours") is not None:
        return event.get("hours")
    if "schedule" in event and event.get("schedule") is not None:
        return event.get("schedule")
    return None


def _extract_dates(event: dict[str, Any]) -> Any:
    if "dates" in event and event.get("dates") is not None:
        return event.get("dates")
    start = event.get("start_date")
    end = event.get("end_date")
    if start is not None or end is not None:
        return {"start_date": start, "end_date": end}
    return None


def extract_upcoming_events(
    local_sales_data: dict[str, Any] | None,
    as_of: datetime | None = None,
) -> list[dict[str, Any]]:
    """Return upcoming local sales preserving release metadata and withheld addresses."""
    if not isinstance(local_sales_data, dict):
        return []
    events = local_sales_data.get("events")
    if not isinstance(events, list):
        return []

    reference_time = as_of.astimezone(timezone.utc) if as_of is not None else None
    upcoming: list[dict[str, Any]] = []

    for event in events:
        if not isinstance(event, dict):
            continue
        if record_is_excluded(event, ("id", "title", "platform", "source", "url", "sale_type")):
            continue

        start_dt = parse_iso_datetime(event.get("start_date"))
        end_dt = parse_iso_datetime(event.get("end_date"))
        cutoff_dt = end_dt or start_dt

        if reference_time is not None and cutoff_dt is not None and cutoff_dt < reference_time:
            continue

        address_withheld = bool(event.get("address_withheld"))
        raw_address = event.get("address")
        address = None if (address_withheld or not raw_address) else _sanitize_value(raw_address)

        upcoming.append(
            {
                "id": _sanitize_value(event.get("id")),
                "title": _sanitize_value(event.get("title")),
                "platform": _sanitize_value(event.get("platform")),
                "event_type": _sanitize_value(event.get("event_type")),
                "sale_type": _sanitize_value(event.get("sale_type")),
                "status": _sanitize_value(event.get("status")),
                "start_date": event.get("start_date"),
                "end_date": event.get("end_date"),
                "dates": _extract_dates(event),
                "hours": _extract_hours(event),
                "city": _sanitize_value(event.get("city")),
                "state": _sanitize_value(event.get("state")),
                "zip": _sanitize_value(event.get("zip")),
                "address": address,
                "address_withheld": address_withheld or (address is None),
                "address_release_at": event.get("address_release_at"),
                "location_release_at": event.get("location_release_at"),
                "url": _sanitize_value(event.get("url")),
                "checked": event.get("checked"),
            }
        )

    upcoming.sort(
        key=lambda entry: (
            parse_iso_datetime(entry.get("start_date")) or datetime.max.replace(tzinfo=timezone.utc)
        )
    )
    return upcoming


def _latest_timestamp(candidates: list[str | None]) -> str | None:
    best_dt: datetime | None = None
    best_raw: str | None = None
    for raw in candidates:
        dt = parse_iso_datetime(raw)
        if dt is None:
            continue
        if best_dt is None or dt > best_dt:
            best_dt = dt
            best_raw = raw
    return best_raw


def build_sync_health(
    *,
    local_sales_data: dict[str, Any] | None,
    local_sales_loaded: bool,
    local_sales_error: str | None,
    listings_data: dict[str, Any] | None,
    listings_loaded: bool,
    listings_error: str | None,
    manifest_data: dict[str, Any] | None,
    manifest_loaded: bool,
    manifest_error: str | None,
    rss_data: dict[str, Any] | None,
    rss_loaded: bool,
    rss_error: str | None,
    upcoming_count: int,
    qualified_match_count: int,
) -> dict[str, Any]:
    sales_events = (
        local_sales_data.get("events", [])
        if isinstance(local_sales_data, dict) and isinstance(local_sales_data.get("events"), list)
        else []
    )
    listings_list = (
        listings_data.get("listings", [])
        if isinstance(listings_data, dict) and isinstance(listings_data.get("listings"), list)
        else []
    )
    active_listings_count = sum(
        1 for item in listings_list if isinstance(item, dict) and item.get("active") is True
    )
    sales_list = (
        listings_data.get("sales", [])
        if isinstance(listings_data, dict) and isinstance(listings_data.get("sales"), list)
        else []
    )
    routed_sales_list = (
        listings_data.get("routed_sales", [])
        if isinstance(listings_data, dict) and isinstance(listings_data.get("routed_sales"), list)
        else []
    )
    sources_list = (
        listings_data.get("sources", [])
        if isinstance(listings_data, dict) and isinstance(listings_data.get("sources"), list)
        else []
    )

    manifest_summary = (
        manifest_data.get("summary", {})
        if isinstance(manifest_data, dict) and isinstance(manifest_data.get("summary"), dict)
        else {}
    )
    manifest_items = (
        manifest_data.get("items", [])
        if isinstance(manifest_data, dict) and isinstance(manifest_data.get("items"), list)
        else []
    )
    manifest_local_refs = (
        manifest_data.get("local_reference_photos", [])
        if isinstance(manifest_data, dict)
        and isinstance(manifest_data.get("local_reference_photos"), list)
        else []
    )
    manifest_rss_pins = (
        manifest_data.get("rss_pins", [])
        if isinstance(manifest_data, dict) and isinstance(manifest_data.get("rss_pins"), list)
        else []
    )

    rss_feeds = (
        rss_data.get("feeds", [])
        if isinstance(rss_data, dict) and isinstance(rss_data.get("feeds"), list)
        else []
    )
    rss_items = (
        rss_data.get("items", [])
        if isinstance(rss_data, dict) and isinstance(rss_data.get("items"), list)
        else []
    )
    filtered_rss_feeds = [
        feed for feed in rss_feeds if isinstance(feed, dict) and not record_is_excluded(feed)
    ]
    rss_feeds_ok = sum(
        1 for feed in filtered_rss_feeds if str(feed.get("status", "")).lower() == "ok"
    )
    rss_all_feeds_ok = bool(filtered_rss_feeds) and rss_feeds_ok == len(filtered_rss_feeds)

    local_sales_updated = (
        local_sales_data.get("updated") if isinstance(local_sales_data, dict) else None
    )
    listings_updated = listings_data.get("updated") if isinstance(listings_data, dict) else None
    manifest_generated_at = (
        manifest_data.get("generated_at") if isinstance(manifest_data, dict) else None
    )
    rss_updated = rss_data.get("updated") if isinstance(rss_data, dict) else None

    latest_source_ts = _latest_timestamp(
        [local_sales_updated, listings_updated, manifest_generated_at, rss_updated]
    )

    return {
        "latest_source_timestamp": latest_source_ts,
        "local_sales": {
            "loaded": local_sales_loaded,
            "error": local_sales_error,
            "updated": local_sales_updated,
            "event_count": len(sales_events),
            "upcoming_count": upcoming_count,
        },
        "listings": {
            "loaded": listings_loaded,
            "error": listings_error,
            "updated": listings_updated,
            "total_listings": len(listings_list),
            "active_listings": active_listings_count,
            "sales_count": len(sales_list),
            "routed_sales_count": len(routed_sales_list),
            "sources_count": len(sources_list),
            "qualified_visual_match_count": qualified_match_count,
        },
        "pinterest_local_refs": {
            "loaded": manifest_loaded,
            "error": manifest_error,
            "generated_at": manifest_generated_at,
            "schema_version": (
                manifest_data.get("schema_version") if isinstance(manifest_data, dict) else None
            ),
            "item_count": len(manifest_items),
            "local_reference_photos": (
                manifest_summary.get("local_reference_photos")
                if "local_reference_photos" in manifest_summary
                else len(manifest_local_refs)
            ),
            "rss_pins": (
                manifest_summary.get("rss_pins")
                if "rss_pins" in manifest_summary
                else len(manifest_rss_pins)
            ),
            "categories": manifest_summary.get("categories"),
        },
        "pinterest_rss": {
            "loaded": rss_loaded,
            "error": rss_error,
            "updated": rss_updated,
            "feed_count": len(filtered_rss_feeds),
            "item_count": len(rss_items),
            "feeds_ok": rss_feeds_ok,
            "all_feeds_ok": rss_all_feeds_ok,
        },
    }


def build_alerts_digest(
    data_dir: Path = DEFAULT_DATA_DIR,
    as_of: datetime | None = None,
) -> dict[str, Any]:
    """Build the complete alerts digest dictionary from existing repo data files."""
    local_sales_data, local_sales_loaded, local_sales_error = load_json_file(
        data_dir / "local_sales.json"
    )
    listings_data, listings_loaded, listings_error = load_json_file(data_dir / "listings.json")
    manifest_data, manifest_loaded, manifest_error = load_json_file(
        data_dir / "pinterest_manifest.json"
    )
    rss_data, rss_loaded, rss_error = load_json_file(data_dir / "pinterest_rss_cache.json")

    matches, matches_summary = extract_high_confidence_matches(
        listings_data if isinstance(listings_data, dict) else None
    )
    upcoming_events = extract_upcoming_events(
        local_sales_data if isinstance(local_sales_data, dict) else None,
        as_of=as_of,
    )
    sync_health = build_sync_health(
        local_sales_data=local_sales_data if isinstance(local_sales_data, dict) else None,
        local_sales_loaded=local_sales_loaded,
        local_sales_error=local_sales_error,
        listings_data=listings_data if isinstance(listings_data, dict) else None,
        listings_loaded=listings_loaded,
        listings_error=listings_error,
        manifest_data=manifest_data if isinstance(manifest_data, dict) else None,
        manifest_loaded=manifest_loaded,
        manifest_error=manifest_error,
        rss_data=rss_data if isinstance(rss_data, dict) else None,
        rss_loaded=rss_loaded,
        rss_error=rss_error,
        upcoming_count=len(upcoming_events),
        qualified_match_count=len(matches),
    )

    return {
        "schema_version": 1,
        "generated_at": sync_health["latest_source_timestamp"],
        "exclusions_enforced": True,
        "high_confidence_matches": matches,
        "high_confidence_matches_status": matches_summary,
        "upcoming_events": upcoming_events,
        "sync_health": sync_health,
    }


def write_alerts_digest(
    data_dir: Path = DEFAULT_DATA_DIR,
    output_path: Path = DEFAULT_OUTPUT_PATH,
    as_of: datetime | None = None,
) -> dict[str, Any]:
    """Build and write alerts_digest.json atomically."""
    digest = build_alerts_digest(data_dir=data_dir, as_of=as_of)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = output_path.with_suffix(".json.tmp")
    tmp_path.write_text(json.dumps(digest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp_path.replace(output_path)
    return digest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build static data/alerts_digest.json snapshot for Notification Hub."
    )
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_PATH)
    parser.add_argument("--as-of", type=str, default=None)
    args = parser.parse_args(argv)

    as_of_dt = parse_iso_datetime(args.as_of) if args.as_of else None
    if args.as_of and as_of_dt is None:
        parser.error(f"Invalid --as-of timestamp: {args.as_of!r}")

    write_alerts_digest(data_dir=args.data_dir, output_path=args.output, as_of=as_of_dt)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
