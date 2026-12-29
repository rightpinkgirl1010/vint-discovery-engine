import math

EARTH_RADIUS_MILES = 3958.7613


def _parse_float(value):
    """Parse a finite numeric value (excluding booleans), or return None."""
    if isinstance(value, bool) or value is None:
        return None
    if not isinstance(value, (int, float, str)):
        return None
    try:
        num = float(value)
    except (ValueError, TypeError):
        return None
    if not math.isfinite(num):
        return None
    return num


def _is_valid_lat_lon(lat, lon):
    return -90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0


def _extract_coordinates(event):
    """Extract (lat, lon) from an event dict, or return None if invalid/missing."""
    if not isinstance(event, dict):
        return None

    raw_lat = event.get("latitude")
    if raw_lat is None:
        raw_lat = event.get("lat")

    raw_lon = event.get("longitude")
    if raw_lon is None:
        raw_lon = event.get("lon")
    if raw_lon is None:
        raw_lon = event.get("lng")

    lat = _parse_float(raw_lat)
    lon = _parse_float(raw_lon)
    if lat is None or lon is None or not _is_valid_lat_lon(lat, lon):
        return None
    return lat, lon


def haversine_miles(lat1, lon1, lat2, lon2):
    """Return great-circle distance in miles between two (lat, lon) points."""
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)

    a = (
        math.sin(dp / 2.0) ** 2
        + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    )
    a = min(1.0, max(0.0, a))
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return EARTH_RADIUS_MILES * c


def plan_weekend_route(events, origin=(39.4143, -77.4105), max_miles=25.0):
    """Filter events within max_miles of origin and order by greedy nearest-neighbor.

    Each returned event is a shallow copy with `leg_miles` and `cumulative_miles`
    rounded to two decimal places.
    """
    if not isinstance(origin, (tuple, list)) or len(origin) != 2:
        raise ValueError("origin must be a (lat, lon) pair")

    origin_lat = _parse_float(origin[0])
    origin_lon = _parse_float(origin[1])
    if (
        origin_lat is None
        or origin_lon is None
        or not _is_valid_lat_lon(origin_lat, origin_lon)
    ):
        raise ValueError("origin coordinates must be finite and within valid bounds")

    max_dist = _parse_float(max_miles)
    if max_dist is None or max_dist < 0:
        raise ValueError("max_miles must be a non-negative finite number")

    candidates = []
    for event in events:
        coords = _extract_coordinates(event)
        if coords is None:
            continue
        lat, lon = coords
        if haversine_miles(origin_lat, origin_lon, lat, lon) <= max_dist:
            candidates.append((event, lat, lon))

    route = []
    current_lat, current_lon = origin_lat, origin_lon
    cumulative = 0.0

    while candidates:
        best_idx = 0
        best_dist = float("inf")
        for idx, (_, lat, lon) in enumerate(candidates):
            dist = haversine_miles(current_lat, current_lon, lat, lon)
            if dist < best_dist:
                best_dist = dist
                best_idx = idx

        event, next_lat, next_lon = candidates.pop(best_idx)
        cumulative += best_dist

        stop = dict(event)
        stop["leg_miles"] = round(best_dist, 2)
        stop["cumulative_miles"] = round(cumulative, 2)
        route.append(stop)

        current_lat, current_lon = next_lat, next_lon

    return route
