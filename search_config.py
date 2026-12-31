"""Pure-stdlib configuration management for Attic Radar search settings.

Mirrors the exact `attic-radar-search-config` schema and validation rules used
in `index.html` and `attic_radar_ui_v2.js`, while enforcing strict key
separation from `attic-radar-favorites` and `attic-radar-feedback`.
"""

from __future__ import annotations

import copy
from datetime import datetime, timezone
import json
import math
import re
from typing import Any

SEARCH_CONFIG_KEY = "attic-radar-search-config"
FAVORITES_STORAGE_KEY = "attic-radar-favorites"
FEEDBACK_STORAGE_KEY = "attic-radar-feedback"

SEPARATE_STORAGE_KEYS = (
    FAVORITES_STORAGE_KEY,
    FEEDBACK_STORAGE_KEY,
)

MAX_IMPORT_BYTES = 1_000_000
MAX_CITY_LENGTH = 80
MAX_POSTAL_CODES = 20
MIN_RADIUS_MILES = 1
MAX_RADIUS_MILES = 250
DEFAULT_RADIUS_MILES = 50
MAX_KEYWORDS = 40
MAX_KEYWORD_LENGTH = 100
MAX_CATEGORIES = 8

VALID_CATEGORIES = ("handbag", "shoe", "clothing", "jewelry", "other")
VALID_PHOTO_STATUSES = ("all", "yes", "no")

DEFAULT_SEARCH_CONFIG: dict[str, Any] = {
    "version": 1,
    "location": {
        "city": "Frederick",
        "state": "MD",
        "postalCodes": ["21701", "21702", "21703", "21704"],
        "radiusMiles": DEFAULT_RADIUS_MILES,
    },
    "keywords": {
        "include": [],
        "exclude": ["Sean", "Akademiks"],
    },
    "filters": {
        "categories": [],
        "minPrice": None,
        "maxPrice": None,
        "photoStatus": "all",
    },
}

_STATE_RE = re.compile(r"^[A-Z]{2}$")
_ZIP_RE = re.compile(r"^\d{5}$")


def assert_storage_key_isolation() -> None:
    """Verify `attic-radar-search-config` stays distinct from favorites/feedback."""
    if SEARCH_CONFIG_KEY in SEPARATE_STORAGE_KEYS:
        raise ValueError(
            f"{SEARCH_CONFIG_KEY} must remain separate from {SEPARATE_STORAGE_KEYS}"
        )


def _clean_number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            return None
        try:
            num = float(stripped)
        except ValueError:
            return None
    elif isinstance(value, (int, float)):
        num = float(value)
    else:
        return None
    if not math.isfinite(num) or num < 0:
        return None
    return int(num) if num.is_integer() else round(num, 2)


def _dedupe_strings(
    items: Any,
    *,
    limit: int,
    max_len: int,
    lowercase: bool = False,
) -> list[str]:
    if not isinstance(items, list):
        return []
    seen: set[str] = set()
    result: list[str] = []
    for raw in items:
        if not isinstance(raw, str):
            continue
        cleaned = raw.strip()[:max_len]
        if not cleaned:
            continue
        if lowercase:
            cleaned = cleaned.lower()
        key = cleaned.lower()
        if key in seen:
            continue
        seen.add(key)
        result.append(cleaned)
        if len(result) >= limit:
            break
    return result


def default_search_config() -> dict[str, Any]:
    """Return a fresh deep copy of the default search configuration."""
    return copy.deepcopy(DEFAULT_SEARCH_CONFIG)


def normalize_search_config(raw: Any = None) -> dict[str, Any]:
    """Normalize arbitrary config input into a canonical v1 search config dict."""
    assert_storage_key_isolation()
    source = raw if isinstance(raw, dict) else {}

    raw_location = source.get("location") if isinstance(source.get("location"), dict) else {}
    raw_keywords = source.get("keywords") if isinstance(source.get("keywords"), dict) else {}
    raw_filters = source.get("filters") if isinstance(source.get("filters"), dict) else {}

    city_raw = raw_location.get("city")
    city = city_raw.strip()[:MAX_CITY_LENGTH] if isinstance(city_raw, str) else ""
    if not city:
        city = DEFAULT_SEARCH_CONFIG["location"]["city"]

    state_raw = raw_location.get("state")
    state = state_raw.strip().upper() if isinstance(state_raw, str) else ""
    if not _STATE_RE.match(state):
        state = DEFAULT_SEARCH_CONFIG["location"]["state"]

    if "postalCodes" in raw_location:
        raw_zips = raw_location.get("postalCodes")
        postal_codes: list[str] = []
        seen_zips: set[str] = set()
        if isinstance(raw_zips, list):
            for z in raw_zips:
                if isinstance(z, str):
                    zc = z.strip()
                    if _ZIP_RE.match(zc) and zc not in seen_zips:
                        seen_zips.add(zc)
                        postal_codes.append(zc)
                        if len(postal_codes) >= MAX_POSTAL_CODES:
                            break
    else:
        postal_codes = list(DEFAULT_SEARCH_CONFIG["location"]["postalCodes"])

    radius_raw = raw_location.get("radiusMiles")
    if isinstance(radius_raw, bool) or radius_raw is None:
        radius = DEFAULT_RADIUS_MILES
    else:
        try:
            radius_float = float(radius_raw)
            if math.isfinite(radius_float):
                radius = int(round(radius_float))
                radius = max(MIN_RADIUS_MILES, min(MAX_RADIUS_MILES, radius))
            else:
                radius = DEFAULT_RADIUS_MILES
        except (TypeError, ValueError):
            radius = DEFAULT_RADIUS_MILES

    include = _dedupe_strings(
        raw_keywords.get("include"),
        limit=MAX_KEYWORDS,
        max_len=MAX_KEYWORD_LENGTH,
    )
    if raw_keywords.get("exclude") is None:
        exclude = list(DEFAULT_SEARCH_CONFIG["keywords"]["exclude"])
    else:
        exclude = _dedupe_strings(
            raw_keywords.get("exclude"),
            limit=MAX_KEYWORDS,
            max_len=MAX_KEYWORD_LENGTH,
        )

    categories_raw = _dedupe_strings(
        raw_filters.get("categories"),
        limit=MAX_CATEGORIES,
        max_len=32,
        lowercase=True,
    )
    categories = [c for c in categories_raw if c in VALID_CATEGORIES]

    min_price = _clean_number(raw_filters.get("minPrice"))
    max_price = _clean_number(raw_filters.get("maxPrice"))

    photo_raw = raw_filters.get("photoStatus")
    photo_status = (
        photo_raw.strip().lower()
        if isinstance(photo_raw, str) and photo_raw.strip().lower() in VALID_PHOTO_STATUSES
        else "all"
    )

    return {
        "version": 1,
        "location": {
            "city": city,
            "state": state,
            "postalCodes": postal_codes,
            "radiusMiles": radius,
        },
        "keywords": {
            "include": include,
            "exclude": exclude,
        },
        "filters": {
            "categories": categories,
            "minPrice": min_price,
            "maxPrice": max_price,
            "photoStatus": photo_status,
        },
    }


def validate_search_config(config: Any) -> list[str]:
    """Return a list of validation error messages (empty list when valid)."""
    errors: list[str] = []
    if not isinstance(config, dict):
        return ["Search config must be a JSON object."]

    for forbidden_key in SEPARATE_STORAGE_KEYS:
        if forbidden_key in config:
            errors.append(
                f"Search config must not embed separate storage key '{forbidden_key}'."
            )

    version = config.get("version")
    if version is not None and (isinstance(version, bool) or version != 1):
        errors.append("Unsupported search config version; expected 1.")

    location = config.get("location")
    if location is not None:
        if not isinstance(location, dict):
            errors.append("location must be an object.")
        else:
            city = location.get("city")
            if city is not None and (not isinstance(city, str) or not city.strip()):
                errors.append("location.city must be a non-empty string.")
            state = location.get("state")
            if state is not None and (
                not isinstance(state, str) or not _STATE_RE.match(state.strip().upper())
            ):
                errors.append("location.state must be a 2-letter state code.")
            postal_codes = location.get("postalCodes")
            if postal_codes is not None:
                if not isinstance(postal_codes, list):
                    errors.append("location.postalCodes must be a list of 5-digit strings.")
                else:
                    for z in postal_codes:
                        if not isinstance(z, str) or not _ZIP_RE.match(z.strip()):
                            errors.append(f"Invalid postal code: {z!r} (expected 5 digits).")
                            break
            radius = location.get("radiusMiles")
            if radius is not None:
                if isinstance(radius, bool) or not isinstance(radius, (int, float)):
                    errors.append("location.radiusMiles must be a number between 1 and 250.")
                elif not math.isfinite(radius) or not (
                    MIN_RADIUS_MILES <= int(round(radius)) <= MAX_RADIUS_MILES
                ):
                    errors.append("location.radiusMiles must be between 1 and 250.")

    filters = config.get("filters")
    if filters is not None:
        if not isinstance(filters, dict):
            errors.append("filters must be an object.")
        else:
            raw_min = filters.get("minPrice")
            raw_max = filters.get("maxPrice")
            min_p = _clean_number(raw_min)
            max_p = _clean_number(raw_max)
            if raw_min is not None and min_p is None:
                errors.append("filters.minPrice must be a non-negative finite number or null.")
            if raw_max is not None and max_p is None:
                errors.append("filters.maxPrice must be a non-negative finite number or null.")
            if min_p is not None and max_p is not None and min_p > max_p:
                errors.append("filters.minPrice cannot exceed filters.maxPrice.")
            photo = filters.get("photoStatus")
            if photo is not None and (
                not isinstance(photo, str) or photo.strip().lower() not in VALID_PHOTO_STATUSES
            ):
                errors.append("filters.photoStatus must be 'all', 'yes', or 'no'.")

    return errors


def export_search_config(
    config: dict[str, Any],
    *,
    exported_at: str | None = None,
) -> dict[str, Any]:
    """Serialize a normalized search config backup payload with ISO timestamp."""
    normalized = normalize_search_config(config)
    timestamp = exported_at or datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    payload = copy.deepcopy(normalized)
    payload["exportedAt"] = timestamp
    return payload


def import_search_config(
    payload: str | bytes | dict[str, Any],
    *,
    max_bytes: int = MAX_IMPORT_BYTES,
) -> dict[str, Any]:
    """Validate and normalize an imported search config JSON backup."""
    if isinstance(payload, bytes):
        if len(payload) > max_bytes:
            raise ValueError(f"Config backup exceeds maximum size of {max_bytes} bytes.")
        try:
            parsed = json.loads(payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("Invalid JSON in search config backup.") from exc
    elif isinstance(payload, str):
        if len(payload.encode("utf-8")) > max_bytes:
            raise ValueError(f"Config backup exceeds maximum size of {max_bytes} bytes.")
        try:
            parsed = json.loads(payload)
        except json.JSONDecodeError as exc:
            raise ValueError("Invalid JSON in search config backup.") from exc
    elif isinstance(payload, dict):
        encoded = json.dumps(payload).encode("utf-8")
        if len(encoded) > max_bytes:
            raise ValueError(f"Config backup exceeds maximum size of {max_bytes} bytes.")
        parsed = payload
    else:
        raise ValueError("Search config backup must be a JSON object, string, or bytes.")

    if not isinstance(parsed, dict):
        raise ValueError("Search config backup must decode to a JSON object.")

    version = parsed.get("version")
    if version is not None and (isinstance(version, bool) or version != 1):
        raise ValueError("Unsupported search config version; expected 1.")

    for forbidden_key in SEPARATE_STORAGE_KEYS:
        if forbidden_key in parsed:
            raise ValueError(
                f"Search config backup must not contain separate storage key '{forbidden_key}'."
            )

    candidate = parsed.get("config") if isinstance(parsed.get("config"), dict) else parsed
    errors = validate_search_config(candidate)
    if errors:
        raise ValueError("; ".join(errors))

    return normalize_search_config(candidate)


def _listing_text(listing: dict[str, Any]) -> str:
    parts: list[str] = []
    for field in ("title", "description", "brand", "category", "subcategory", "type", "name"):
        val = listing.get(field)
        if isinstance(val, str) and val.strip():
            parts.append(val.strip())
    return " ".join(parts).lower()


def _has_photo(listing: dict[str, Any]) -> bool:
    for field in ("image", "image_url", "img", "photo", "thumbnail"):
        val = listing.get(field)
        if isinstance(val, str) and val.strip():
            return True
    images = listing.get("images")
    return isinstance(images, list) and any(isinstance(i, str) and i.strip() for i in images)


def matches_search_config(listing: dict[str, Any], config: dict[str, Any]) -> bool:
    """Return True if a listing dict satisfies keyword and filter constraints."""
    cfg = normalize_search_config(config)
    text = _listing_text(listing)

    for term in cfg["keywords"]["exclude"]:
        if term.lower() in text:
            return False

    includes = cfg["keywords"]["include"]
    if includes and not any(term.lower() in text for term in includes):
        return False

    categories = cfg["filters"]["categories"]
    if categories:
        raw_cat = str(listing.get("category") or listing.get("type") or "").strip().lower()
        if raw_cat not in categories:
            return False

    min_price = cfg["filters"]["minPrice"]
    max_price = cfg["filters"]["maxPrice"]
    if min_price is not None or max_price is not None:
        price = _clean_number(listing.get("price"))
        if price is None:
            return False
        if min_price is not None and price < min_price:
            return False
        if max_price is not None and price > max_price:
            return False

    photo_status = cfg["filters"]["photoStatus"]
    if photo_status == "yes" and not _has_photo(listing):
        return False
    if photo_status == "no" and _has_photo(listing):
        return False

    return True
