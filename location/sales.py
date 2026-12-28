"""Sale-event classification, cached geocoding, and Frederick-radius filtering."""
import hashlib
import json
import math
import pathlib
import re
import time

from location.geocoding import geocode_public_address, geocode_neighborhood

CENTER = (39.4143, -77.4105)
DEFAULT_RADIUS_MILES = 50
SALE_PATTERN = re.compile(r"\b(estate|yard|garage|tag|moving|rummage|community) sale\b|\bauction\b", re.I)


def is_sale_event(row):
    if not isinstance(row, dict):
        return False
    if row.get("event_type") or row.get("sale_date") or row.get("event_date") or row.get("start_date"):
        return True
    return bool(SALE_PATTERN.search(" ".join(str(row.get(k, "")) for k in ("title", "description", "category"))))


def _address_parts(row):
    address = str(row.get("address") or row.get("street_address") or "").strip()
    city = str(row.get("city") or "Frederick").strip()
    state = str(row.get("state") or "MD").strip()
    zipcode = str(row.get("zip") or row.get("postal_code") or "").strip()
    if not re.search(r"^\s*\d{1,6}\s+\S+", address):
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


def enrich_sale_events(rows, cache_path=".cache/geocode_cache.json", radius_miles=DEFAULT_RADIUS_MILES):
    """Geocode exact public addresses or approximate explicitly named neighborhoods."""
    cache_file = pathlib.Path(cache_path)
    try:
        cache = json.loads(cache_file.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        cache = {}
    changed, output = False, []
    for original in rows:
        row = dict(original)
        if not is_sale_event(row):
            continue
        row["is_sale_event"] = True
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
        if geo:
            row.update({k: v for k, v in geo.items() if v is not None})
            row["geocode_status"] = "matched" if precision == "address_range" else "neighborhood_approximate"
            row["map_precision"] = precision
            row["distance_miles"] = round(distance_miles(CENTER[0], CENTER[1], geo["latitude"], geo["longitude"]), 1)
            row["within_search_radius"] = row["distance_miles"] <= radius_miles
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
