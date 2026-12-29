"""Sale-event classification, cached geocoding, and Frederick-radius filtering."""
import hashlib
import json
import math
import pathlib
import re
import time

from location.geocoding import geocode_public_address, geocode_neighborhood

CENTER = (39.4143, -77.4105)
DEFAULT_RADIUS_MILES = 100
SALE_PATTERN = re.compile(r"\b(estate|yard|garage|tag|moving|rummage|community) sale\b|\bauction\b", re.I)


def is_sale_event(row):
    if not isinstance(row, dict):
        return False
    if row.get("event_type") == "archive_discovery":
        return False
    if row.get("event_type") or row.get("sale_date") or row.get("event_date") or row.get("start_date"):
        return True
    return bool(SALE_PATTERN.search(" ".join(str(row.get(k, "")) for k in ("title", "description", "category"))))


def _address_parts(row):
    address = str(row.get("address") or row.get("street_address") or "").strip()
    city = str(row.get("city") or "Frederick").strip()
    state = str(row.get("state") or "MD").strip()
    zipcode = str(row.get("zip") or row.get("postal_code") or "").strip()
    if not re.search(r"^\s*\d{1,6}[A-Za-z]?(?:-\d{1,6}[A-Za-z]?)?\s+\S+", address):
        return None
    return address, city, state, zipcode


def distance_miles(lat1, lon1, lat2, lon2):
    radius = 3958.7613
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(min(1, a)))


def _cache_key(parts):
    return hashlib.sha256("|".join(parts).lower().encode("utf-8")).hexdigest()


def _neighborhood_parts(row):
    neighborhood = str(row.get("neighborhood") or row.get("neighbourhood") or row.get("district") or row.get("subdivision") or "").strip()
    city = str(row.get("city") or "Frederick").strip()
    state = str(row.get("state") or "MD").strip()
    zipcode = str(row.get("zip") or row.get("postal_code") or "").strip()
    return (neighborhood, city, state, zipcode) if neighborhood else None



def load_sale_event_rows(path):
    """Read sale events from a JSON snapshot without failing the collection run."""
    try:
        data = json.loads(pathlib.Path(path).read_text(encoding="utf-8-sig"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return []
    if isinstance(data, list):
        return [row for row in data if isinstance(row, dict)]
    if not isinstance(data, dict):
        return []
    rows = data.get("events") or data.get("sales") or []
    return [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []


def load_local_sales_seeds(path="data/local_sales_seeds.json"):
    """Load committed public discovery seeds; absent or malformed files are harmless."""
    try:
        data = json.loads(pathlib.Path(path).read_text(encoding="utf-8-sig"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return []
    if not isinstance(data, dict):
        return []
    rows = data.get("sources") or []
    return [row for row in rows if isinstance(row, dict) and isinstance(row.get("url"), str)]


def save_geocoded_sale_events(rows, path="data/geocoded_sales.json", updated=None):
    """Persist one map-ready, deduplicated-by-consumer event snapshot."""
    target = pathlib.Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "updated": updated,
        "center": {"latitude": CENTER[0], "longitude": CENTER[1]},
        "default_radius_miles": DEFAULT_RADIUS_MILES,
        "events": [dict(row) for row in rows if isinstance(row, dict)],
    }
    temporary = target.with_suffix(target.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    temporary.replace(target)
    return payload["events"]

_WITHHELD_ADDRESS_PATTERN = re.compile(
    r"\\b(?:street\\s+|full\\s+|exact\\s+)?(?:address|location)\\s+"
    r"(?:(?:is|will\\s+be|to\\s+be|being)\\s+)?"
    r"(?:withheld|hidden|released|provided|revealed|disclosed|sent|shared|available)\\b",
    re.I,
)


def _address_is_withheld(row):
    """Recognize withheld-address flags and common public-event release wording."""
    flag = row.get("address_withheld")
    if flag is True or str(flag or "").strip().casefold() in {"true", "yes", "1"}:
        return True
    if row.get("address") is None and (row.get("address_release_at") or row.get("location_release_at")):
        return True
    text = " ".join(
        str(row.get(key) or "")
        for key in ("address", "street_address", "location", "description", "notes", "details")
    )
    if _WITHHELD_ADDRESS_PATTERN.search(text):
        return True
    lowered = text.casefold()
    return any(phrase in lowered for phrase in (
        "address to be released",
        "address will be released",
        "location to be released",
        "location will be released",
        "full address after registration",
        "address after registration",
        "address upon registration",
    ))


def enrich_sale_events(rows, cache_path=".cache/geocode_cache.json", radius_miles=DEFAULT_RADIUS_MILES):
    """Geocode exact public addresses or approximate explicitly named neighborhoods."""
    cache_file = pathlib.Path(cache_path)
    try:
        cache = json.loads(cache_file.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        cache = {}
    changed, output = False, []
    for original in rows:
        if not isinstance(original, dict):
            continue
        row = dict(original)
        if not is_sale_event(row):
            continue
        row["is_sale_event"] = True
        # A withheld address must remain visible as an event, but must never be geocoded or pinned.
        if _address_is_withheld(row):
            row["address"] = None
            row["address_withheld"] = True
            row["latitude"] = None
            row["longitude"] = None
            row["geocode_status"] = "location_not_specific"
            row["within_search_radius"] = None
            row["location_scope"] = "city_zip" if (row.get("city") or row.get("zip") or row.get("postal_code")) else "unknown"
            if not row.get("address_release_at") and row.get("location_release_at"):
                row["address_release_at"] = row["location_release_at"]
            if not row.get("source_url") and row.get("url"):
                row["source_url"] = row["url"]
            output.append(row)
            continue
        # Keep provider-supplied coordinates; otherwise geocode only a full public address.
        if row.get("latitude") is not None and row.get("longitude") is not None and _address_parts(row):
            try:
                row["latitude"], row["longitude"] = float(row["latitude"]), float(row["longitude"])
                row["distance_miles"] = round(distance_miles(CENTER[0], CENTER[1], row["latitude"], row["longitude"]), 1)
                row["within_search_radius"] = row["distance_miles"] <= radius_miles
                row["geocode_status"] = row.get("geocode_status") or "provider_coordinates"
                row["map_precision"] = "address_range"
                output.append(row)
                continue
            except (TypeError, ValueError):
                pass
        parts = _address_parts(row)
        precision = "address_range"
        if not parts:
            parts = _neighborhood_parts(row)
            precision = "neighborhood"
        if not parts:
            row["geocode_status"] = "location_not_specific"
            row["within_search_radius"] = None
            output.append(row)
            continue
        key = precision + ":" + _cache_key(parts)
        # Only successful matches are cacheable. A prior no-match (including one
        # recorded before Geoapify was configured) must be retried on later runs.
        if key in cache and cache[key]:
            geo = cache[key]
        else:
            try:
                geo = geocode_public_address(*parts) if precision == 'address_range' else geocode_neighborhood(*parts)
                if geo:
                    cache[key] = geo
                    changed = True
                time.sleep(1.1 if precision == "neighborhood" else 0.25)
            except Exception as exc:
                row["geocode_status"] = "error"
                row["geocode_message"] = str(exc)[:160]
                geo = None
        if isinstance(geo, dict):
            try:
                lat, lon = float(geo["latitude"]), float(geo["longitude"])
                dist = round(distance_miles(CENTER[0], CENTER[1], lat, lon), 1)
            except (KeyError, TypeError, ValueError):
                row["geocode_status"] = "error"
                row["geocode_message"] = "Invalid coordinates in geocode result"
                row["within_search_radius"] = None
            else:
                row.update({k: v for k, v in geo.items() if v is not None})
                row["latitude"], row["longitude"] = lat, lon
                row["geocode_status"] = "matched" if precision == "address_range" else "neighborhood_approximate"
                row["map_precision"] = precision
                row["distance_miles"] = dist
                row["within_search_radius"] = dist <= radius_miles
        else:
            row.setdefault("geocode_status", "not_found" if precision == "address_range" else "neighborhood_not_found")
            row["within_search_radius"] = None
        output.append(row)
    if changed:
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        temp = cache_file.with_suffix(".tmp")
        temp.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(cache_file)
    return output
